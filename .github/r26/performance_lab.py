"""R26: cold-load laboratory comparison of unchanged source and scratch font discovery candidate.
No production writes, no live telemetry or indexing, no deployment. Asset candidates are pixel-exact only.
"""
import argparse
from collections import defaultdict
from contextlib import ExitStack
from functools import partial
from hashlib import sha256
import gzip
import http.server
import io
import json
import mimetypes
from pathlib import Path
import re
import shutil
import statistics
import subprocess
import tempfile
import threading
from urllib.parse import urlsplit, unquote
from PIL import Image
from playwright.sync_api import sync_playwright

ROOT=Path(__file__).resolve().parents[2]
PAGES=["index.html","founding-500.html","occupations.html","pricing.html","experience.html","platform.html","industry-05.html","roles/plumber.html"]
FONT_HOSTS={"fonts.googleapis.com","fonts.gstatic.com"}
IMPORT=b'@import url("https://fonts.googleapis.com/css2?family=DM+Sans:wght@300;400;500;600&display=swap");\n'
PRE1=b'<link href="https://fonts.googleapis.com" rel="preconnect"/>'
PRE2=b'<link crossorigin="anonymous" href="https://fonts.gstatic.com" rel="preconnect"/>'
FONT_LINK=b'<link href="https://fonts.googleapis.com/css2?family=DM+Sans:wght@300;400;500;600&amp;display=swap" rel="stylesheet"/>'
PROFILES={"desktop":{"width":1920,"height":1080,"latency":20,"downKbps":10000,"upKbps":2000,"cpu":1,"mobile":False,"dpr":1},"mobile":{"width":390,"height":844,"latency":80,"downKbps":1600,"upKbps":750,"cpu":4,"mobile":True,"dpr":2}}

def require(v,msg):
    if not v:raise RuntimeError(msg)

def assets_experiment(out):
    reports=[]
    assetdir=out/"lossless-asset-candidates";assetdir.mkdir(exist_ok=True)
    for name in ("logo-dark-transparent.webp","logo-light-transparent.webp","logo.webp","today-dark.webp","today-light.webp","flow.webp","quotation.webp"):
        p=ROOT/"assets"/name
        with Image.open(p) as im:
            im.load()
            rgba=im.convert("RGBA")
            pixels=sha256(rgba.tobytes()).hexdigest()
            options={k:im.info[k] for k in ("icc_profile","exif","xmp") if k in im.info}
            f=io.BytesIO()
            rgba.save(f,format="WEBP",lossless=True,method=6,exact=True,**options)
            data=f.getvalue()
            with Image.open(io.BytesIO(data)) as decoded:
                same=decoded.size==im.size and sha256(decoded.convert("RGBA").tobytes()).hexdigest()==pixels
                metadata=all(decoded.info.get(k)==v for k,v in options.items())
            accepted=bool(same and metadata and len(data)<p.stat().st_size)
            report={"path":"assets/"+name,"dimensions":list(im.size),"originalBytes":p.stat().st_size,"candidateBytes":len(data),"exactDecodedPixels":same,"preservedMetadata":metadata,"smaller":len(data)<p.stat().st_size,"eligibleForReview":accepted,"originalSha256":sha256(p.read_bytes()).hexdigest(),"candidateSha256":sha256(data).hexdigest(),"decodedPixelSha256":pixels}
            if accepted:(assetdir/name).write_bytes(data)
            reports.append(report)
    (out/"asset-comparison.json").write_text(json.dumps(reports,indent=2)+"\n")
    print("R26_ASSET_RESULT "+json.dumps(reports),flush=True)
    return reports

def create_font_candidate(stage):
    shutil.copytree(ROOT,stage,ignore=shutil.ignore_patterns(".git",".github"))
    css=stage/"styles.css"
    s=css.read_bytes();require(s.count(IMPORT)==1,"unexpected shared font import")
    css.write_bytes(s.replace(IMPORT,b"",1))
    pages=list(stage.rglob("*.html"));require(len(pages)==98,"candidate page inventory")
    for p in pages:
        old=p.read_bytes()
        require(old.count(PRE1)==1 and old.count(PRE2)==1,"unexpected preconnect markup "+str(p))
        require(FONT_LINK not in old,"existing font link")
        require(old.count(b'<meta content="noindex, follow" name="robots"/>')==1,"indexing hold missing")
        n=old.replace(PRE1,b"",1).replace(PRE2,b"",1)
        # Preserve each existing URL form, including the root-relative 404 page.
        pat=rb'<link href="((?:\.\./|/)?styles\.css)" rel="stylesheet"/>'
        head,sep,body=n.partition(b"</head>")
        require(sep==b"</head>","missing head boundary "+str(p))
        matches=list(re.finditer(pat,head))
        require(len(matches)==1,"shared stylesheet missing or ambiguous "+str(p))
        href=matches[0].group(1).decode("ascii")
        target=stage/href.lstrip("/") if href.startswith("/") else p.parent/href
        require(target.resolve()==css.resolve(),"shared stylesheet does not resolve to root styles.css: "+str(p))
        head=re.sub(pat,lambda m:PRE1+PRE2+FONT_LINK+m.group(0),head,count=1)
        require(head.count(PRE1)==1 and head.count(PRE2)==1 and head.count(FONT_LINK)==1,"font declarations not unique "+str(p))
        n=head+sep+body
        require(n.split(b"</head>",1)[1]==old.split(b"</head>",1)[1],"body changed")
        p.write_bytes(n)
    require(b"enabled:false" in (stage/"founding-registration.js").read_bytes(),"registration hold missing")
    print("R26_FONT_PREFLIGHT "+json.dumps({"pages":len(pages),"stylesResolved":len(pages),"bodyPreserved":len(pages),"noindexPreserved":len(pages),"scratchOnly":True}),flush=True)
    return len(pages)

class Handler(http.server.SimpleHTTPRequestHandler):
    """Consistent loopback server; gzip text, no persistent browser cache."""
    def log_message(self,*args):pass
    def do_GET(self):
        p=Path(self.translate_path(self.path))
        if p.is_dir():p=p/"index.html"
        if not p.is_file():self.send_error(404);return
        data=p.read_bytes()
        mime=mimetypes.guess_type(str(p))[0] or "application/octet-stream"
        compressed=(mime.startswith("text/") or mime in ("application/javascript","application/json","application/xml")) and "gzip" in self.headers.get("Accept-Encoding","")
        if compressed:data=gzip.compress(data,compresslevel=6,mtime=0)
        self.send_response(200)
        self.send_header("Content-Type",mime)
        self.send_header("Content-Length",str(len(data)))
        self.send_header("Cache-Control","no-store")
        if compressed:self.send_header("Content-Encoding","gzip")
        self.end_headers()
        try:self.wfile.write(data)
        except (BrokenPipeError,ConnectionResetError):pass

def start_server(stack,root):
    server=stack.enter_context(http.server.ThreadingHTTPServer(("127.0.0.1",0),partial(Handler,directory=str(root))))
    threading.Thread(target=server.serve_forever,daemon=True).start()
    stack.callback(server.shutdown)
    return "http://127.0.0.1:"+str(server.server_port)

OBS="""()=>{
 window.__r26={lcp:0,lcpElement:null,shifts:[],tasks:[]};
 const store=window.__r26;
 const watch=(type,fn)=>{try{new PerformanceObserver(list=>list.getEntries().forEach(fn)).observe({type,buffered:true})}catch(e){store['unsupported_'+type]=true}};
 watch('largest-contentful-paint',e=>{store.lcp=e.startTime;store.lcpElement=e.element?{tag:e.element.tagName,id:e.element.id,cls:String(e.element.className||'').slice(0,100)}:null});
 watch('layout-shift',e=>{if(!e.hadRecentInput)store.shifts.push({time:e.startTime,value:e.value})});
 watch('longtask',e=>store.tasks.push({start:e.startTime,duration:e.duration}));
}"""
READ="""()=>{
 const r=window.__r26, nav=performance.getEntriesByType('navigation')[0], paints=performance.getEntriesByType('paint'), resources=performance.getEntriesByType('resource');
 let cls=0,sum=0,first=-1,last=-1;
 for(const e of r.shifts){if(last<0||e.time-last>=1000||e.time-first>=5000){sum=0;first=e.time}sum+=e.value;last=e.time;cls=Math.max(cls,sum)}
 const fontCss=resources.filter(e=>e.name.includes('fonts.googleapis.com'));
 const fontFiles=resources.filter(e=>e.name.includes('fonts.gstatic.com'));
 const images=Array.from(document.images).filter(i=>{const b=i.getBoundingClientRect();return b.width>0&&b.height>0&&b.top<innerHeight&&b.bottom>0});
 const fontFaces=Array.from(document.fonts).filter(f=>f.family.replace(/["']/g,'')==='DM Sans');
 return {lcpMs:r.lcp,lcpElement:r.lcpElement,cls,fcpMs:paints.find(e=>e.name==='first-contentful-paint')?.startTime??null,
 ttfbMs:nav.responseStart,domContentLoadedMs:nav.domContentLoadedEventEnd,loadMs:nav.loadEventEnd,
 observedLongTaskBlockingMs:r.tasks.reduce((a,t)=>a+Math.max(0,t.duration-50),0),longTaskCount:r.tasks.length,
 resourceCount:resources.length,fontCssDiscoveryMs:fontCss.length?Math.min(...fontCss.map(e=>e.startTime)):null,fontFileDiscoveryMs:fontFiles.length?Math.min(...fontFiles.map(e=>e.startTime)):null,
 fontsLoaded:fontFaces.filter(f=>f.status==='loaded').length,viewport:[innerWidth,innerHeight],documentWidth:document.documentElement.scrollWidth,
 brokenAboveFoldImages:images.filter(i=>!i.complete||!i.naturalWidth).map(i=>i.getAttribute('src')),
 theme:document.documentElement.dataset.theme||'dark',unsupported:Object.keys(r).filter(k=>k.startsWith('unsupported_'))};
}"""

def one(browser,origin,path,profile,theme):
    c=browser.new_context(viewport={"width":profile["width"],"height":profile["height"]},device_scale_factor=profile["dpr"],is_mobile=profile["mobile"],has_touch=profile["mobile"],reduced_motion="reduce",service_workers="block",locale="en-ZA",timezone_id="Africa/Johannesburg")
    errors=[];blocked=[];bad_http=[];network={};loaded=[]
    def route(r):
        u=urlsplit(r.request.url)
        if r.request.method in ("GET","HEAD") and (r.request.url.startswith(origin+"/") or (u.scheme=="https" and u.hostname in FONT_HOSTS and u.port in (None,443))):
            r.continue_()
        else:
            blocked.append({"method":r.request.method,"host":u.hostname,"path":u.path});r.abort()
    c.route("**/*",route)
    c.add_init_script("try{localStorage.setItem('turbine-theme',"+json.dumps(theme)+")}catch(e){};("+OBS+")()")
    p=c.new_page();p.on("pageerror",lambda e:errors.append(str(e)))
    p.on("response",lambda r:bad_http.append({"status":r.status,"path":urlsplit(r.url).path}) if r.status>=400 else None)
    session=c.new_cdp_session(p)
    session.send("Network.enable")
    session.send("Network.setCacheDisabled",{"cacheDisabled":True})
    session.send("Network.emulateNetworkConditions",{"offline":False,"latency":profile["latency"],"downloadThroughput":profile["downKbps"]*1000/8,"uploadThroughput":profile["upKbps"]*1000/8})
    session.send("Emulation.setCPUThrottlingRate",{"rate":profile["cpu"]})
    session.on("Network.responseReceived",lambda e:network.update({e["requestId"]:{"type":e.get("type","Other"),"host":urlsplit(e["response"]["url"]).hostname,"path":urlsplit(e["response"]["url"]).path,"status":e["response"]["status"]}}))
    session.on("Network.loadingFinished",lambda e:loaded.append((e["requestId"],e["encodedDataLength"])))
    try:
        r=p.goto(origin+"/"+path,wait_until="load",timeout=45000)
        require(r is not None and r.status==200,"HTTP navigation failure")
        p.evaluate("async()=>{await document.fonts.ready}")
        p.wait_for_timeout(1600)
        m=p.evaluate(READ)
        counts=defaultdict(float)
        for rid,sz in loaded:counts[network.get(rid,{}).get("type","Other")]+=sz
        m["encodedNetworkBytes"]=round(sum(counts.values()));m["encodedBytesByResourceType"]={k:round(v) for k,v in counts.items()}
        m["pageErrors"]=errors;m["blocked"]=blocked;m["httpErrors"]=bad_http
        m["valid"]=not(errors or blocked or bad_http or m["unsupported"] or m["brokenAboveFoldImages"] or not m["fontsLoaded"] or not m["lcpMs"] or m["documentWidth"]>profile["width"]+1 or m["theme"]!=theme)
        return m
    finally:c.close()

def summarize(rows):
    groups=defaultdict(list)
    for r in rows:groups[(r["page"],r["variant"])].append(r)
    results=[]
    for path in PAGES:
        both={}
        for variant in ("baseline","early-font-discovery"):
            data=groups[(path,variant)]
            vals=[r["metrics"] for r in data if r.get("metrics",{}).get("valid")]
            med={}
            for k in ("lcpMs","fcpMs","cls","fontCssDiscoveryMs","fontFileDiscoveryMs","encodedNetworkBytes","observedLongTaskBlockingMs"):
                values=[m[k] for m in vals if m.get(k) is not None]
                med[k]=round(statistics.median(values),3) if values else None
            both[variant]={"valid":len(vals),"expected":3,"median":med}
        results.append({"page":path,**both})
    return results

def main():
    a=argparse.ArgumentParser();a.add_argument("--profile",choices=PROFILES,required=True);a.add_argument("--output",type=Path,required=True);a.add_argument("--assets",action="store_true")
    args=a.parse_args();out=args.output.resolve();out.mkdir(parents=True,exist_ok=True)
    require(out!=ROOT and ROOT not in out.parents,"evidence outside repository only")
    if args.assets:assets_experiment(out)
    profile=PROFILES[args.profile];rows=[]
    with tempfile.TemporaryDirectory(prefix="r26-scratch-") as td,ExitStack() as stack:
        stage=Path(td)/"candidate";count=create_font_candidate(stage)
        origins={"baseline":start_server(stack,ROOT),"early-font-discovery":start_server(stack,stage)}
        with sync_playwright() as pw:
            browser=pw.chromium.launch(headless=True)
            for path in PAGES:
                for repeat in range(3):
                    variants=("baseline","early-font-discovery") if repeat%2==0 else ("early-font-discovery","baseline")
                    for variant in variants:
                        row={"page":path,"variant":variant,"repeat":repeat+1,"profile":args.profile,"theme":"dark"}
                        try:row["metrics"]=one(browser,origins[variant],path,profile,"dark")
                        except Exception as e:row["error"]=str(e)
                        rows.append(row)
                        print("R26_LOAD "+json.dumps(row),flush=True)
            browser.close()
    summary={"source":subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT,text=True).strip(),"profile":args.profile,"emulation":profile,"candidatePages":count,"expectedLoads":len(PAGES)*6,"observedLoads":len(rows),"validLoads":sum(bool(r.get("metrics",{}).get("valid")) for r in rows),"pages":summarize(rows),"scope":"Cold isolated laboratory load samples, not field CrUX, not Lighthouse, not INP. Dark theme only for performance comparison. No production change."}
    (out/"performance-report.json").write_text(json.dumps({"summary":summary,"rows":rows},indent=2)+"\n")
    print("R26_PERFORMANCE_RESULT "+json.dumps(summary),flush=True)
    require(not subprocess.check_output(["git","status","--porcelain"],cwd=ROOT,text=True).strip(),"working source mutated")
    if summary["validLoads"]!=summary["expectedLoads"]:raise SystemExit(1)
if __name__=="__main__":main()

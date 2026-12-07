"""Final live-site audit: read-only; no production deployment or activation."""
import argparse,collections,concurrent.futures,gzip,hashlib,importlib.util,json,socket,ssl,statistics,subprocess,time,urllib.error,urllib.parse,urllib.request
from pathlib import Path
from types import SimpleNamespace
ROOT=Path(__file__).resolve().parents[2]
ORIGIN="https://www.turbine-os.com"
BASE="96c60b9e98a4630b9c03cc76ef0ae25f47101a4f"
TREE="c3f562a3e5dd98b24bcdc0cd2b561eafbdb54cc0"
HOSTS={"www.turbine-os.com","turbine-os.com","access-mark.github.io"}
def git(*a):return subprocess.check_output(["git",*a],cwd=ROOT,text=True).strip()
def guard():
    assert git("rev-parse",BASE+"^{tree}")==TREE
    changes=git("diff","--name-only",BASE,"HEAD").splitlines()
    assert all(p.startswith(".github/live-final/") or p==".github/workflows/web01-r65l-final-live-audit.yml" for p in changes),changes
def files():
    paths=[p for p in git("ls-tree","-r","--name-only",BASE).splitlines() if not any(x.startswith(".") for x in p.split("/")) and p!="CNAME"]
    assert len(paths)==166 and sum(p.endswith(".html") for p in paths)==100
    return paths
def module(path,name):
    s=importlib.util.spec_from_file_location(name,ROOT/path);m=importlib.util.module_from_spec(s);s.loader.exec_module(m);return m
def save(out,name,data):
    (out/name).write_text(json.dumps(data,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
class SafeRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        u=urllib.parse.urlsplit(newurl)
        if u.hostname not in HOSTS or u.scheme not in ("http","https") or u.username or u.password:raise RuntimeError("redirect outside audit: "+newurl)
        if urllib.parse.urlsplit(req.full_url).scheme=="https" and u.scheme!="https":raise RuntimeError("HTTPS downgrade")
        return super().redirect_request(req,fp,code,msg,headers,newurl)
def get(url):
    start=time.monotonic();opener=urllib.request.build_opener(SafeRedirect(),urllib.request.HTTPSHandler(context=ssl.create_default_context()))
    req=urllib.request.Request(url,headers={"User-Agent":"TURBINE-R65L-ReadOnly-Audit/1.0","Accept-Encoding":"identity","Cache-Control":"no-cache"},method="GET")
    try:r=opener.open(req,timeout=20)
    except urllib.error.HTTPError as e:r=e
    with r:
        data=r.read(8*1024*1024+1);assert len(data)<=8*1024*1024
        if r.headers.get("Content-Encoding","").lower()=="gzip":data=gzip.decompress(data)
        return {"requested":url,"final":r.geturl(),"status":r.status,"bytes":len(data),"ms":round((time.monotonic()-start)*1000,1),"sha256":hashlib.sha256(data).hexdigest(),"contentType":r.headers.get("Content-Type"),"cacheControl":r.headers.get("Cache-Control"),"xRobotsTag":r.headers.get("X-Robots-Tag"),"strictTransportSecurity":r.headers.get("Strict-Transport-Security"),"contentSecurityPolicy":r.headers.get("Content-Security-Policy")},data
def fetch_file(path):
    try:
        row,data=get(ORIGIN+"/"+urllib.parse.quote(path,safe="/"));row["path"]=path
        row["expectedSha256"]=hashlib.sha256((ROOT/path).read_bytes()).hexdigest()
        row["match"]=row["sha256"]==row["expectedSha256"]
        row["pass"]=row["match"] and (row["status"]==200 or path=="404.html" and row["status"]==404) and urllib.parse.urlsplit(row["final"]).hostname=="www.turbine-os.com"
        return row
    except Exception as e:return {"path":path,"pass":False,"error":str(e)}
def crawl(out):
    probes=[]
    for url in (ORIGIN+"/index.html",ORIGIN+"/","https://turbine-os.com/index.html","http://www.turbine-os.com/index.html","http://turbine-os.com/index.html","https://access-mark.github.io/TURBINE-Gold-Master-LIVE/index.html",ORIGIN+"/__r65l_audit_nonexistent_96c60b9e__.html"):
        try:row,_=get(url);probes.append(row)
        except Exception as e:probes.append({"requested":url,"error":str(e)})
    dns={}
    for host in sorted(HOSTS):
        try:dns[host]=sorted({r[4][0] for r in socket.getaddrinfo(host,443,type=socket.SOCK_STREAM)})
        except Exception as e:dns[host]={"error":str(e)}
    try:
        with socket.create_connection(("www.turbine-os.com",443),timeout=15) as raw:
            with ssl.create_default_context().wrap_socket(raw,server_hostname="www.turbine-os.com") as conn:
                cert=conn.getpeercert();tls={"verified":True,"protocol":conn.version(),"expires":cert.get("notAfter"),"subjectAltName":cert.get("subjectAltName"),"issuer":cert.get("issuer")}
    except Exception as e:tls={"verified":False,"error":str(e)}
    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:rows=list(pool.map(fetch_file,files()))
    for row in rows:print("LIVE_FILE "+json.dumps(row),flush=True)
    summary={"origin":ORIGIN,"release":BASE,"releaseTree":TREE,"dns":dns,"tls":tls,"probes":probes,"filesExpected":len(rows),"filesPassed":sum(r["pass"] for r in rows),"htmlExpected":100,"htmlPassed":sum(r["pass"] for r in rows if r["path"].endswith(".html")),"supportingExpected":66,"supportingPassed":sum(r["pass"] for r in rows if not r["path"].endswith(".html")),"exactByteMatches":sum(r.get("match",False) for r in rows),"failures":[r for r in rows if not r["pass"]],"nonexistentPath404":probes[-1].get("status")==404,"scope":"Actual public HTTPS GETs; exact bytes connect prior link, SEO and content evidence to deployment. No external link traversal, service writes or activation."}
    save(out,"live-file-audit.json",{"summary":summary,"files":rows});print("LIVE_CRAWL_RESULT "+json.dumps(summary),flush=True)
    return summary["filesPassed"]==len(rows) and tls.get("verified") and summary["nonexistentPath404"] and probes[0].get("status")==200 and probes[1].get("status")==200
def render(args,out):
    from playwright.sync_api import sync_playwright
    g=module(".github/r65l/geometry.py","geometry");qa=g.qa
    pages=sorted(p for p in files() if p.endswith(".html"))[args.shard::2]
    w,h=(390,844) if args.profile=="mobile" else (1920,1080);rows=[]
    with sync_playwright() as pw:
        browser=pw.chromium.launch(headless=True)
        for path in pages:
            row={"page":path,"theme":args.theme,"viewport":[w,h],"issues":[]}
            c,errors,blocked,bad,font=qa.make_context(browser,ORIGIN,w,h,args.theme);p=c.new_page()
            try:
                start=time.monotonic();stable=qa.ready(p,ORIGIN,path);row["readyMs"]=round((time.monotonic()-start)*1000)
                met=p.evaluate(qa.METRICS);row["metrics"]=met
                geom=p.evaluate(g.GEOM,g.M["reviewCriteria"]);row["geometry"]=geom
                ax=qa.axe_scan(p,args.axe);row["axe"]=ax
                if not stable:row["issues"].append("unstable layout")
                if met["theme"]!=args.theme:row["issues"].append("theme mismatch")
                if met["documentSize"][0]>w+1:row["issues"].append("horizontal overflow")
                if met["brokenVisibleImages"]:row["issues"].append("broken visible images")
                if not met["loadedDMFaces"]:row["issues"].append("font not loaded")
                if ax["violations"]:row["issues"].append("automated WCAG violations")
                bad=[x for x in bad if not(path=="404.html" and x.get("url")==ORIGIN+"/404.html" and x.get("status")==404)]
                if errors or blocked or bad or font:row["issues"].append("browser/network error")
                row["network"]={"errors":errors,"blocked":blocked,"http":bad,"fonts":font}
                if path in {"index.html","pricing.html","product-stack.html","trade-partnerships.html","enterprise.html","about.html","founding-500.html","getting-started.html"}:
                    name=path.replace("/","-")+"-"+args.profile+"-"+args.theme+".png"
                    p.screenshot(path=str(out/name),full_page=True,animations="disabled",timeout=30000);row["screenshot"]=name
            except Exception as e:row["issues"].append(str(e))
            finally:c.close()
            rows.append(row);print("LIVE_RENDER_PAGE "+json.dumps({"page":path,"issues":row["issues"],"reviewFlags":dict(collections.Counter(f["kind"] for f in row.get("geometry",{}).get("flags",[]))),"readyMs":row.get("readyMs")}),flush=True)
        browser.close()
    flags=collections.Counter(f["kind"] for r in rows for f in r.get("geometry",{}).get("flags",[]))
    summary={"origin":ORIGIN,"profile":args.profile,"theme":args.theme,"shard":args.shard,"expected":len(pages),"completed":len(rows),"passed":sum(not r["issues"] for r in rows),"axeScans":sum("axe" in r for r in rows),"screenshots":sum("screenshot" in r for r in rows),"reviewCounts":dict(flags),"failures":[{"page":r["page"],"issues":r["issues"],"network":r.get("network"),"axe":r.get("axe",{}).get("violations")} for r in rows if r["issues"]],"scope":"Live Chromium render and automated WCAG checks; not physical-device or subjective visual certification."}
    save(out,"live-render.json",{"summary":summary,"rows":rows});print("LIVE_RENDER_RESULT "+json.dumps(summary),flush=True)
    return summary["passed"]==len(pages) and not any(flags[k] for k in ("leading-image-extra-margin","consecutive-tile-paragraph-gap","note-after-grid-gap"))
def performance(args,out):
    from playwright.sync_api import sync_playwright
    perf=module(".github/r64/performance.py","perf");lab=perf.lab
    pages=("index.html","pricing.html","founding-500.html","enterprise.html","trade-partnerships.html","product-stack.html","command.html","about.html","getting-started.html","trial.html","experience.html")
    rows=[]
    with sync_playwright() as pw:
        browser=pw.chromium.launch(headless=True)
        for path in pages:
            for theme in ("dark","light"):
                for repeat in range(3):
                    r={"page":path,"theme":theme,"repeat":repeat+1}
                    try:r["metrics"]=lab.one(browser,ORIGIN,path,lab.PROFILES[args.profile],theme)
                    except Exception as e:r["error"]=str(e)
                    rows.append(r);print("LIVE_PERF_SAMPLE "+json.dumps(r),flush=True)
        browser.close()
    summaries=[];issues=[]
    for path in pages:
        for theme in ("dark","light"):
            samples=[r["metrics"] for r in rows if r["page"]==path and r["theme"]==theme and r.get("metrics",{}).get("valid")]
            m={k:round(statistics.median(s[k] for s in samples),3) if samples else None for k in ("lcpMs","fcpMs","cls","encodedNetworkBytes","observedLongTaskBlockingMs","ttfbMs")}
            summaries.append({"page":path,"theme":theme,"valid":len(samples),"median":m})
            if len(samples)!=3:issues.append([path,theme,"invalid samples",len(samples)])
            else:
                if m["cls"]>.05:issues.append([path,theme,"CLS exceeds established absolute budget",m["cls"]])
                if m["lcpMs"]>=2500:issues.append([path,theme,"LCP exceeds absolute budget",m["lcpMs"]])
                if args.profile=="mobile" and path in ("index.html","founding-500.html") and m["lcpMs"]>=2000:issues.append([path,theme,"priority mobile LCP exceeds budget",m["lcpMs"]])
    report={"origin":ORIGIN,"profile":args.profile,"expected":len(pages)*6,"valid":sum(bool(r.get("metrics",{}).get("valid")) for r in rows),"summary":summaries,"issues":issues,"scope":"Cold-load live lab samples from GitHub runner; actual network plus fixed emulated network/CPU. Not South African field data; no INP or CrUX claims."}
    save(out,"live-performance.json",{"report":report,"rows":rows});print("LIVE_PERFORMANCE_RESULT "+json.dumps(report),flush=True)
    return report["valid"]==report["expected"] and not issues
def interactions(args,out):
    from playwright.sync_api import sync_playwright
    qa=module(".github/r58/experience.py","interactions");original=qa.make_context
    def guarded(*a,**kw):
        c,errors,blocked,bad,font=original(*a,**kw)
        def route(r):
            u=urllib.parse.urlsplit(r.request.url);decoded=urllib.parse.unquote_plus(r.request.url).lower()
            if r.request.method not in ("GET","HEAD") or any(x in decoded for x in ("sample@example.invalid","synthetic test","synthetic business","synthetic qualification only")):
                blocked.append({"method":r.request.method,"host":u.hostname,"path":u.path});r.abort();return
            r.fallback()
        c.route("**/*",route);return c,errors,blocked,bad,font
    qa.make_context=guarded;w,h=(390,844) if args.profile=="mobile" else (1920,1080)
    with sync_playwright() as pw:
        browser=pw.chromium.launch(headless=True);ok=qa.interaction_job(browser,ORIGIN,SimpleNamespace(width=w,height=h),out);browser.close()
    return ok
def main():
    p=argparse.ArgumentParser();p.add_argument("mode",choices=("crawl","render","performance","interactions"));p.add_argument("--output",type=Path,required=True);p.add_argument("--profile",choices=("mobile","desktop"));p.add_argument("--theme",choices=("dark","light"));p.add_argument("--shard",type=int,choices=(0,1));p.add_argument("--axe",type=Path)
    a=p.parse_args();guard();out=a.output.resolve();assert ROOT!=out and ROOT not in out.parents;out.mkdir(parents=True,exist_ok=True)
    ok=crawl(out) if a.mode=="crawl" else {"render":render,"performance":performance,"interactions":interactions}[a.mode](a,out)
    if not ok:raise SystemExit(1)
if __name__=="__main__":main()

"""R20 isolated browser qualification. No live traffic, posting or deployment."""
import argparse
import functools
import hashlib
import http.server
import json
import os
from pathlib import Path
import subprocess
import threading
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
BASELINE = "10a569d896043acc40f9c850676d7fb217dae996"
PROPS = """display visibility opacity position z-index box-sizing width height min-width max-width min-height max-height
top right bottom left margin-top margin-right margin-bottom margin-left padding-top padding-right padding-bottom padding-left
font-family font-size font-weight font-style line-height letter-spacing color background-color background-image
border-top-width border-right-width border-bottom-width border-left-width border-top-color border-right-color border-bottom-color border-left-color
border-radius box-shadow text-align text-decoration-line text-transform white-space overflow-wrap word-break
overflow-x overflow-y gap row-gap column-gap grid-template-columns grid-template-rows grid-column-start grid-row-start
flex-direction flex-wrap justify-content align-items align-self aspect-ratio object-fit transform content outline-width outline-color""".split()
SNAP = """props => {
 const rect=e=>{const r=e.getBoundingClientRect();return [r.x,r.y,r.width,r.height].map(v=>Math.round(v*100)/100)};
 const style=(e,pseudo=null)=>{const s=getComputedStyle(e,pseudo);return props.map(p=>s.getPropertyValue(p))};
 const nodes=Array.from(document.querySelectorAll('html,body,body *')).filter(e=>!['SCRIPT','STYLE','LINK','META'].includes(e.tagName.toUpperCase()));
 return {viewport:[innerWidth,innerHeight],scroll:[document.documentElement.scrollWidth,document.documentElement.scrollHeight],theme:document.documentElement.dataset.theme||'dark',
 elements:nodes.map(e=>[e.tagName,e.id,e.getAttribute('class')||'',rect(e),style(e),style(e,'::before'),style(e,'::after')]),
 smallText:nodes.filter(e=>e.getClientRects().length&&e.childNodes.length&&Array.from(e.childNodes).some(n=>n.nodeType===3&&n.textContent.trim())&&parseFloat(getComputedStyle(e).fontSize)<12).map(e=>({tag:e.tagName,id:e.id,cls:e.getAttribute('class'),size:getComputedStyle(e).fontSize})).slice(0,30)};
}"""
class Handler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass

def snapshot(browser, origin, path, width, height, theme, css):
    context = browser.new_context(viewport={"width":width,"height":height},device_scale_factor=1, reduced_motion="reduce",service_workers="block",locale="en-ZA",timezone_id="Africa/Johannesburg")
    page = context.new_page()
    errors = []
    requests = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    def route(r):
        u=r.request.url
        if not u.startswith(origin+"/") or r.request.method not in ("GET","HEAD"):
            requests.append({"blocked":u,"method":r.request.method})
            r.abort()
        elif u.split("?")[0].endswith("/founding-500.css"):
            r.fulfill(status=200,content_type="text/css",body=css)
        else:
            r.continue_()
    context.route("**/*",route)
    page.add_init_script("try{localStorage.setItem('turbine-theme',"+json.dumps(theme)+")}catch(e){}")
    page.on("response",lambda r: errors.append("HTTP "+str(r.status)+" "+r.url) if r.status>=400 and r.url.startswith(origin+"/") else None)
    try:
        resp=page.goto(origin+"/"+path,wait_until="load",timeout=30000)
        if not resp or resp.status!=200: raise RuntimeError("page status "+str(resp.status if resp else None))
        page.evaluate("document.fonts.ready")
        page.evaluate("""async()=>{const images=Array.from(document.images); for(const i of images)i.loading='eager'; await Promise.all(images.map(i=>i.decode().catch(()=>{}))); await document.fonts.ready; await new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))}""")
        state=page.evaluate(SNAP,PROPS)
        state["errors"]=errors
        state["nonGetRequests"]=[r for r in requests if r["method"] not in ("GET","HEAD")]
        # Every page is genuinely rendered; screenshots hashed for a reproducible evidence index.
        shot=page.screenshot(animations="disabled",full_page=True,timeout=30000)
        state["screenshotSha256"]=hashlib.sha256(shot).hexdigest()
        return state
    finally:
        context.close()

def difference(a,b):
    diffs={}
    for k in ("viewport","scroll","theme","errors","nonGetRequests"):
        if a[k]!=b[k]: diffs[k]=[a[k],b[k]]
    if len(a["elements"])!=len(b["elements"]): diffs["nodeCount"]=[len(a["elements"]),len(b["elements"])]
    changes=[]
    for x,y in zip(a["elements"],b["elements"]):
        if x==y: continue
        changed={"element":y[:3]}
        if x[3]!=y[3]: changed["rect"]=[x[3],y[3]]
        for idx,label in [(4,"style"),(5,"before"),(6,"after")]:
            d={p:[v,w] for p,v,w in zip(PROPS,x[idx],y[idx]) if v!=w}
            if d: changed[label]=d
        changes.append(changed)
    if changes: diffs["changedNodes"]=len(changes);diffs["examples"]=changes[:3]
    return diffs

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--width",type=int,required=True)
    ap.add_argument("--height",type=int,required=True)
    ap.add_argument("--smoke",action="store_true")
    args=ap.parse_args()
    old=subprocess.check_output(["git","show",BASELINE+":founding-500.css"],cwd=ROOT,text=True)
    new=(ROOT/"founding-500.css").read_text()
    pages=sorted(p.relative_to(ROOT).as_posix() for p in ROOT.rglob("*.html") if not any(part.startswith(".") for part in p.relative_to(ROOT).parts))
    if len(pages)!=98: raise RuntimeError("expected 98 pages, found "+str(len(pages)))
    if args.smoke: pages=["index.html","founding-500.html","pricing.html","occupations.html","industry-05.html","industry-03.html","getting-started.html","why-turbine.html"]
    handler=functools.partial(Handler,directory=str(ROOT))
    with http.server.ThreadingHTTPServer(("127.0.0.1",0),handler) as server:
        thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
        origin="http://127.0.0.1:"+str(server.server_port)
        rows=[];failures=[]
        try:
            with sync_playwright() as p:
                browser=p.chromium.launch(headless=True)
                for theme in ("dark","light"):
                    for path in pages:
                        try:
                            a=snapshot(browser,origin,path,args.width,args.height,theme,old)
                            b=snapshot(browser,origin,path,args.width,args.height,theme,new)
                            diff=difference(a,b)
                            row={"page":path,"theme":theme,"viewport":[args.width,args.height],"computedDifferences":diff,"baselineScreenshotSha256":a["screenshotSha256"],"candidateScreenshotSha256":b["screenshotSha256"],"pixelHashEqual":a["screenshotSha256"]==b["screenshotSha256"],"candidateSmallText":b["smallText"],"candidateHorizontalOverflow":b["scroll"][0]>args.width,"candidateErrors":b["errors"]}
                            rows.append(row)
                            if not row["pixelHashEqual"]:
                                a2=snapshot(browser,origin,path,args.width,args.height,theme,old)
                                row["baselineRepeatScreenshotSha256"]=a2["screenshotSha256"]
                                row["baselineRepeatPixelHashEqual"]=a["screenshotSha256"]==a2["screenshotSha256"]
                            if diff or not row["pixelHashEqual"] or b["errors"] or b["nonGetRequests"]: failures.append(row)
                            print(json.dumps(row,ensure_ascii=True),flush=True)
                        except Exception as exc:
                            failures.append({"page":path,"theme":theme,"error":str(exc)})
                            print(json.dumps(failures[-1]),flush=True)
                browser.close()
        finally: server.shutdown()
    report={"expected":len(pages)*2,"rendered":len(rows),"failures":len(failures),"horizontalOverflow":sum(r["candidateHorizontalOverflow"] for r in rows),"smallTextPages":sum(bool(r["candidateSmallText"]) for r in rows),"baseline":BASELINE,"candidate":subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT,text=True).strip(),"scope":"CSS equivalence; external fonts intentionally blocked; no live-site or manual visual acceptance"}
    print("R20_RESULT "+json.dumps(report),flush=True)
    summary=os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary,"a",encoding="utf-8") as f: f.write("## CSS equivalence\n\n"+json.dumps(report,indent=2)+"\n")
    if failures or len(rows)!=len(pages)*2: raise SystemExit(1)

if __name__=="__main__":
    main()

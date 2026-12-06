"""Fixed-scope, read-only native navigation preflight. No retries or forced clicks."""
import argparse, functools, http.server, importlib.util, json, subprocess, tarfile, tempfile, threading, time
from pathlib import Path
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright, expect
ROOT=Path(__file__).resolve().parents[2]
BASE="b40fcf05eef0ebe6e7ac53b975e68da1ebd51063"
CANDIDATE="a785a6f7cf4baf1697269bc04873428ea2754f4a"
spec=importlib.util.spec_from_file_location("qa",ROOT/".github/r46/experience_qualification.py")
qa=importlib.util.module_from_spec(spec);spec.loader.exec_module(qa)
ROUTES=(
    ('#enterprise-plan a[href="enterprise.html"]','enterprise.html','main h1'),
    ('#enterprise-discovery a[href="pricing.html#capacity-packs"]','pricing.html#capacity-packs','#capacity-packs'),
    ('#trade-pricing a[href="trade-partnerships.html"]','trade-partnerships.html','main h1'),
    ('.page-hero a[href="contact.html#trade-partnership-enquiry"]','contact.html#trade-partnership-enquiry','#trade-partnership-enquiry a[href="#request"]'),
)
class Handler(qa.Handler):
    def __init__(self,*a,delay=0,**kw):
        self.delay=delay;super().__init__(*a,**kw)
    def do_GET(self):
        if urlsplit(self.path).path.endswith(("/styles.css","/founding-500.css")):
            time.sleep(self.delay)
        super().do_GET()
def snapshot(target):
    return target.evaluate("""e=>{
      const r=e.getBoundingClientRect(),x=r.x+r.width/2,y=r.y+r.height/2,h=document.elementFromPoint(x,y),s=getComputedStyle(e);
      return {url:location.href,ready:document.readyState,fonts:document.fonts.status,loadedFaces:[...document.fonts].filter(f=>f.status==='loaded').length,
        css:[...document.styleSheets].map(z=>z.href),rect:[r.x,r.y,r.width,r.height],centerHit:h===e||e.contains(h),hit:h?{tag:h.tagName,id:h.id,cls:String(h.className)}:null,
        href:e.getAttribute('href'),display:s.display,visibility:s.visibility,scrollY:scrollY,pendingImages:[...document.images].filter(i=>!i.complete&&i.loading!=='lazy').map(i=>i.getAttribute('src'))};
    }""")
EVENTS="""()=>{for(const type of ['pointerdown','pointerup','click'])document.addEventListener(type,e=>{
  const t=e.target,a=t.closest?.('a');console.debug('TURBINE_NAV_PROBE '+JSON.stringify({type,href:a?.getAttribute('href')||null,target:t.tagName,x:e.clientX,y:e.clientY,ready:document.readyState,fonts:document.fonts.status,prevented:e.defaultPrevented}));
},true)}"""
def run_case(browser,origin,release,sha,delay,mode,js,theme,rep,out):
    c,errors,blocked,bad,font=qa.make_context(browser,origin,390,844,theme,js=js)
    if js:c.add_init_script("("+EVENTS+")()")
    p=c.new_page();events=[];requests=[];steps=[]
    def log(msg):
        if msg.text.startswith("TURBINE_NAV_PROBE "):
            try:events.append(json.loads(msg.text[len("TURBINE_NAV_PROBE "):]))
            except ValueError:events.append({"raw":msg.text})
    p.on("console",log)
    p.on("request",lambda r:requests.append({"url":r.url,"method":r.method}) if r.is_navigation_request() else None)
    row={"release":release,"sha":sha,"cssDelayMs":int(delay*1000),"mode":mode,"js":js,"theme":theme,"repeat":rep,"steps":steps,"pass":False}
    key=f"{release}-{int(delay*1000)}-{mode}-js{int(js)}-{theme}-{rep}"
    c.tracing.start(screenshots=True,snapshots=True,sources=False)
    try:
        p.goto(origin+"/pricing.html#enterprise-plan",wait_until="domcontentloaded",timeout=30000)
        for selector,destination,marker in ROUTES:
            link=p.locator(selector);expect(link).to_have_count(1)
            step={"selector":selector,"expected":origin+"/"+destination,"before":snapshot(link),"requestStart":len(requests),"eventStart":len(events)}
            steps.append(step)
            if mode=="settled":
                p.wait_for_load_state("load",timeout=30000)
                p.evaluate("async()=>{await document.fonts.ready}")
                link.evaluate("e=>e.scrollIntoView({block:'center',inline:'nearest',behavior:'instant'})")
                last=None;same=0
                for _ in range(30):
                    now=snapshot(link)
                    if now["rect"]==last and now["centerHit"]:same+=1
                    else:same=0
                    last=now["rect"]
                    if same>=3:break
                    p.wait_for_timeout(70)
                step["settled"]=snapshot(link)
                if same<3 or not step["settled"]["centerHit"]:raise AssertionError("unstable or obscured target")
            # Native single click, including early navigation while subsequent page resources load.
            # Preserve the original URL assertion timeout and do not force, retry or redirect.
            try:
                link.click(timeout=10000)
                expect(p).to_have_url(step["expected"],timeout=5000)
                expect(p.locator(marker).first).to_be_attached()
            finally:
                step["afterUrl"]=p.url
                step["navigationRequests"]=requests[step.pop("requestStart"):]
                step["nativeEvents"]=events[step.pop("eventStart"):]
        if errors or blocked or bad or font:raise AssertionError("browser/request errors")
        row["pass"]=True
    except Exception as e:
        row["error"]=str(e).split("\nAria snapshot:")[0][:2400]
        try:p.screenshot(path=str(out/(key+"-failure.png")),timeout=5000)
        except Exception:pass
    finally:
        row["errors"]={"page":errors,"blocked":blocked,"http":bad,"font":font}
        if row["pass"]:c.tracing.stop()
        else:c.tracing.stop(path=str(out/(key+"-trace.zip")))
        c.close()
    return row
def main():
    ap=argparse.ArgumentParser();ap.add_argument("--output",type=Path,required=True);a=ap.parse_args()
    out=a.output.resolve();out.mkdir(parents=True,exist_ok=True)
    rows=[]
    with tempfile.TemporaryDirectory(prefix="r65h-p3-") as td,sync_playwright() as pw:
        browser=pw.webkit.launch(headless=True)
        for release,sha in (("R65G",BASE),("P3",CANDIDATE)):
            stage=Path(td)/release;stage.mkdir()
            archive=Path(td)/(release+".tar")
            with archive.open("wb") as f:subprocess.run(["git","archive",sha],cwd=ROOT,stdout=f,check=True)
            with tarfile.open(archive) as tar:tar.extractall(stage,filter="data")
            for delay in (0,.35):
                handler=functools.partial(Handler,directory=str(stage),delay=delay)
                with http.server.ThreadingHTTPServer(("127.0.0.1",0),handler) as server:
                    threading.Thread(target=server.serve_forever,daemon=True).start()
                    origin="http://127.0.0.1:"+str(server.server_port)
                    try:
                        for mode in ("early","settled"):
                            for js in (True,False):
                                for theme in ("dark","light"):
                                    for rep in (1,2):
                                        r=run_case(browser,origin,release,sha,delay,mode,js,theme,rep,out);rows.append(r)
                                        (out/"cases.json").write_text(json.dumps(rows,indent=2))
                                        print("R65H_P3_NAV_CASE "+json.dumps(r),flush=True)
                    finally:server.shutdown()
        browser.close()
    report={"expected":64,"completed":len(rows),"passed":sum(r["pass"] for r in rows),"byReleaseMode":{f"{v}-{m}":{"passed":sum(r["pass"] for r in rows if r["release"]==v and r["mode"]==m),"expected":16} for v in ("R65G","P3") for m in ("early","settled")},"failed":[{k:r[k] for k in ("release","cssDelayMs","mode","js","theme","repeat","error") if k in r} for r in rows if not r["pass"]],"scope":"WebKit local native navigation stress diagnostic; original E2E qualification remains mandatory. Instrumentation may affect timing. No assertion removed, no retry, no live submission."}
    (out/"summary.json").write_text(json.dumps(report,indent=2))
    print("R65H_P3_NAV_RESULT "+json.dumps(report),flush=True)
    if len(rows)!=64 or not all(r["pass"] for r in rows):raise SystemExit(1)
if __name__=="__main__":main()

"""R27P2 strict visual parity: independent browser repeats and identical font inputs.
No pixel tolerances, masks, rasterisation overrides or selection of matching samples.
Network performance and live-font accessibility qualification remain separate jobs.
"""
import argparse
from contextlib import ExitStack
from hashlib import sha256
from pathlib import Path
import importlib.util
import json
import re
import subprocess
import tarfile
import tempfile
from playwright.sync_api import sync_playwright
from PIL import Image, ImageChops
ROOT=Path(__file__).resolve().parents[2]
BASE="79aa073de73838115a6453c9982aef2e983c896d"
FONT_URL=re.compile(r"^https://fonts\.(?:googleapis|gstatic)\.com/")
PAGES=["index.html","founding-500.html","pricing.html","occupations.html","my-business.html","trial.html","experience.html","industry-05.html"]
LAYOUT="""()=>Array.from(document.querySelectorAll('body *')).filter(e=>{const r=e.getBoundingClientRect();return r.width>0&&r.height>0&&getComputedStyle(e).visibility!=='hidden'}).map(e=>{const r=e.getBoundingClientRect(),s=getComputedStyle(e);return [e.tagName,e.id,[r.x,r.y,r.width,r.height].map(n=>Math.round(n*100)/100),s.fontFamily,s.fontSize,s.fontWeight,s.lineHeight,s.color,s.backgroundColor,s.padding,s.margin]})"""
def load(name,p):
    s=importlib.util.spec_from_file_location(name,p);m=importlib.util.module_from_spec(s);s.loader.exec_module(m);return m
lab=load("r26lab",ROOT/".github/r26/performance_lab.py")
qa=load("r24qa",ROOT/".github/r24/experience_qualification.py")
def digest(data):return sha256(data).hexdigest()
def layout_hash(page):return digest(json.dumps(page.evaluate(LAYOUT),ensure_ascii=True).encode())
class FontInputs:
    """Record unmodified live font response bytes in the first baseline only.
    Replay the same response for every other capture of that pair. Never write
    font binaries into source or artifacts; preserve URL and body digest receipts.
    """
    def __init__(self):
        self.responses={};self.locked=False
    def handler(self,seen,issues):
        def handle(route):
            request=route.request;url=request.url
            try:
                if request.method!="GET":raise ValueError("unexpected font method")
                if url not in self.responses:
                    if self.locked:raise ValueError("font request absent from baseline: "+url)
                    response=route.fetch(max_redirects=0,timeout=30000)
                    if response.status!=200:raise ValueError("font response HTTP "+str(response.status))
                    body=response.body()
                    if not body:raise ValueError("empty font response")
                    headers={k:v for k,v in response.headers.items() if k.lower() not in ("content-encoding","content-length","transfer-encoding","connection")}
                    self.responses[url]=(headers,body)
                headers,body=self.responses[url]
                seen[url]=digest(body)
                route.fulfill(status=200,headers=headers,body=body)
            except Exception as e:
                issues.append("font input: "+str(e))
                route.abort()
        return handle
    def receipts(self):
        return {url:{"sha256":digest(body),"bytes":len(body)} for url,(_,body) in sorted(self.responses.items())}
def capture(pw,origin,path,w,h,theme,dest,inputs):
    # A fresh process for each fixed capture avoids shared compositor/font caches.
    browser=pw.chromium.launch(headless=True)
    c=None
    try:
        c,errors,blocked,bad,font=qa.make_context(browser,origin,w,h,theme)
        seen={};font_input_errors=[]
        c.route(FONT_URL,inputs.handler(seen,font_input_errors))
        p=c.new_page();layout_stable=qa.ready(p,origin,path)
        p.evaluate("""async()=>{await document.fonts.ready;await new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))}""")
        # Fixed warm-up for every source. It is retained as evidence, never chosen as the result.
        warmup=dest.with_name(dest.stem+"-warmup.png")
        warm_bytes=p.screenshot(path=str(warmup),full_page=True,animations="disabled",timeout=30000)
        # No retry-to-match: the two fixed measured frames must both agree.
        p.wait_for_timeout(250)
        layout_a=layout_hash(p)
        metrics=p.evaluate(qa.METRICS)
        img=p.screenshot(path=str(dest),full_page=True,animations="disabled",timeout=30000)
        p.wait_for_timeout(250)
        layout_b=layout_hash(p)
        repeat=p.screenshot(full_page=True,animations="disabled",timeout=30000)
        layout_c=layout_hash(p)
        a,b=digest(img),digest(repeat)
        pixel_stable=a==b
        geometry_stable=layout_a==layout_b==layout_c
        if not pixel_stable:
            dest.with_name(dest.stem+"-unstable-frame.png").write_bytes(repeat)
        # Warm-up images that are different are retained for diagnosis.
        if digest(warm_bytes)==a:warmup.unlink()
        return {"stable":layout_stable and pixel_stable and geometry_stable,
                "layoutStable":layout_stable and geometry_stable,"pixelStable":pixel_stable,
                "layoutSha256":layout_a,"layoutSamples":[layout_a,layout_b,layout_c],
                "screenshotSha256":a,"screenshotSamples":[a,b],"warmupSha256":digest(warm_bytes),
                "fontsLoaded":metrics["loadedDMFaces"],"fontInputs":dict(sorted(seen.items())),
                "issues":errors+blocked+bad+font+font_input_errors,"documentSize":metrics["documentSize"]}
    finally:
        if c is not None:c.close()
        browser.close()
def equal(a,b):
    return a["layoutSha256"]==b["layoutSha256"] and a["screenshotSha256"]==b["screenshotSha256"]
def pixel_diagnostics(a,b):
    with Image.open(a) as x,Image.open(b) as y:
        if x.size!=y.size:return {"sizeMismatch":[list(x.size),list(y.size)]}
        diff=ImageChops.difference(x.convert("RGB"),y.convert("RGB"))
        r,g,blue=diff.split();maximum=ImageChops.lighter(ImageChops.lighter(r,g),blue);hist=maximum.histogram()
        return {"changedPixels":sum(hist[1:]),"totalPixels":x.width*x.height,"maxChannelDelta":max(i for i,n in enumerate(hist) if n),"bounds":diff.getbbox()}
def main():
    a=argparse.ArgumentParser();a.add_argument("--width",type=int,required=True);a.add_argument("--height",type=int,required=True);a.add_argument("--output",type=Path,required=True)
    args=a.parse_args();out=args.output.resolve();out.mkdir(parents=True,exist_ok=True)
    lab.require(out!=ROOT and ROOT not in out.parents,"evidence outside source")
    rows=[]
    with tempfile.TemporaryDirectory(prefix="r27p2-parity-") as td,ExitStack() as stack:
        base=Path(td)/"baseline";base.mkdir();archive=Path(td)/"baseline.tar"
        with archive.open("wb") as f:subprocess.run(["git","archive",BASE],cwd=ROOT,stdout=f,check=True)
        with tarfile.open(archive) as tar:tar.extractall(base,filter="data")
        old=lab.start_server(stack,base);new=lab.start_server(stack,ROOT)
        with sync_playwright() as pw:
            for p in PAGES:
                for theme in ("dark","light"):
                    key=p[:-5]+"-"+theme;inputs=FontInputs()
                    def shot(origin,suffix):
                        return capture(pw,origin,p,args.width,args.height,theme,out/(key+"-"+suffix+".png"),inputs)
                    # Fixed independent captures, with source order reversed on the repeat.
                    b=shot(old,"baseline");inputs.locked=True
                    c=shot(new,"candidate")
                    cr=shot(new,"candidate-repeat")
                    br=shot(old,"baseline-repeat")
                    captures=(b,c,cr,br)
                    same=equal(b,c)
                    baseline_repeat=equal(b,br);candidate_repeat=equal(c,cr)
                    font_equal=bool(b["fontInputs"]) and all(x["fontInputs"]==b["fontInputs"] for x in captures)
                    ok=same and baseline_repeat and candidate_repeat and font_equal and all(x["stable"] and x["fontsLoaded"]>0 and not x["issues"] for x in captures)
                    row={"page":p,"theme":theme,"baseline":b,"candidate":c,"baselineRepeat":br,"candidateRepeat":cr,
                         "baselineRepeatEqual":baseline_repeat,"candidateRepeatEqual":candidate_repeat,"fontInputsEqual":font_equal,
                         "fontReceipts":inputs.receipts(),"equal":same,"pass":ok}
                    if not same:row["pixelDiagnostics"]=pixel_diagnostics(out/(key+"-baseline.png"),out/(key+"-candidate.png"))
                    if not baseline_repeat:row["baselineRepeatPixels"]=pixel_diagnostics(out/(key+"-baseline.png"),out/(key+"-baseline-repeat.png"))
                    if not candidate_repeat:row["candidateRepeatPixels"]=pixel_diagnostics(out/(key+"-candidate.png"),out/(key+"-candidate-repeat.png"))
                    rows.append(row);print("R27_PARITY_PAIR "+json.dumps(row),flush=True)
    r={"width":args.width,"height":args.height,"expected":16,"pairs":len(rows),"passed":sum(x["pass"] for x in rows),"source":subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT,text=True).strip(),"baseline":BASE,"protocol":"fixed warm-up; two exact frames in each of four fresh processes; identical recorded font inputs; strict hashes"}
    (out/"parity-report.json").write_text(json.dumps({"summary":r,"rows":rows},indent=2)+"\n")
    print("R27_PARITY_RESULT "+json.dumps(r),flush=True)
    if len(rows)!=16 or r["passed"]!=16:raise SystemExit(1)
if __name__=="__main__":main()

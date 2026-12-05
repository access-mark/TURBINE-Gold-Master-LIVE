"""R27P1 strict parity against deployed R28; no tolerance, masks or relaxed stability."""
import argparse
from contextlib import ExitStack
from hashlib import sha256
from pathlib import Path
import importlib.util
import json
import subprocess
import tarfile
import tempfile
from playwright.sync_api import sync_playwright
from PIL import Image, ImageChops
ROOT=Path(__file__).resolve().parents[2]
BASE="79aa073de73838115a6453c9982aef2e983c896d"
def load(name,p):
    s=importlib.util.spec_from_file_location(name,p);m=importlib.util.module_from_spec(s);s.loader.exec_module(m);return m
lab=load("r26lab",ROOT/".github/r26/performance_lab.py")
qa=load("r24qa",ROOT/".github/r24/experience_qualification.py")
PAGES=["index.html","founding-500.html","pricing.html","occupations.html","my-business.html","trial.html","experience.html","industry-05.html"]
def capture(browser,origin,path,w,h,theme,dest):
    c,errors,blocked,bad,font=qa.make_context(browser,origin,w,h,theme)
    try:
        p=c.new_page();stable=qa.ready(p,origin,path)
        metrics=p.evaluate(qa.METRICS)
        # Compare actual text and visible element geometry, not network timing.
        layout=p.evaluate("""()=>Array.from(document.querySelectorAll('body *')).filter(e=>{const r=e.getBoundingClientRect();return r.width>0&&r.height>0&&getComputedStyle(e).visibility!=='hidden'}).map(e=>{const r=e.getBoundingClientRect(),s=getComputedStyle(e);return [e.tagName,e.id,[r.x,r.y,r.width,r.height].map(n=>Math.round(n*100)/100),s.fontFamily,s.fontSize,s.fontWeight,s.lineHeight,s.color,s.backgroundColor,s.padding,s.margin]})""")
        img=p.screenshot(path=str(dest),full_page=True,animations="disabled",timeout=30000)
        return {"stable":stable,"layoutSha256":sha256(json.dumps(layout,ensure_ascii=True).encode()).hexdigest(),"screenshotSha256":sha256(img).hexdigest(),"fontsLoaded":metrics["loadedDMFaces"],"issues":errors+blocked+bad+font,"documentSize":metrics["documentSize"]}
    finally:c.close()
def pixel_diagnostics(a,b):
    # Diagnostic only: the exact original screenshot/hash gate remains unchanged.
    with Image.open(a) as x, Image.open(b) as y:
        if x.size!=y.size:return {"sizeMismatch":[list(x.size),list(y.size)]}
        diff=ImageChops.difference(x.convert("RGB"),y.convert("RGB"))
        r,g,blue=diff.split()
        maximum=ImageChops.lighter(ImageChops.lighter(r,g),blue)
        hist=maximum.histogram()
        return {"changedPixels":sum(hist[1:]),"totalPixels":x.width*x.height,"maxChannelDelta":max(i for i,n in enumerate(hist) if n),"bounds":diff.getbbox()}
def main():
    a=argparse.ArgumentParser();a.add_argument("--width",type=int,required=True);a.add_argument("--height",type=int,required=True);a.add_argument("--output",type=Path,required=True)
    args=a.parse_args();out=args.output.resolve();out.mkdir(parents=True,exist_ok=True)
    lab.require(out!=ROOT and ROOT not in out.parents,"evidence outside source")
    rows=[]
    with tempfile.TemporaryDirectory(prefix="r27-parity-") as td,ExitStack() as stack:
        base=Path(td)/"baseline";base.mkdir()
        archive=Path(td)/"baseline.tar"
        with archive.open("wb") as f:subprocess.run(["git","archive",BASE],cwd=ROOT,stdout=f,check=True)
        with tarfile.open(archive) as tar:tar.extractall(base,filter="data")
        old=lab.start_server(stack,base);new=lab.start_server(stack,ROOT)
        with sync_playwright() as pw:
            browser=pw.chromium.launch(headless=True)
            for p in PAGES:
                for theme in ("dark","light"):
                    key=p[:-5]+"-"+theme
                    b=capture(browser,old,p,args.width,args.height,theme,out/(key+"-baseline.png"))
                    c=capture(browser,new,p,args.width,args.height,theme,out/(key+"-candidate.png"))
                    same=b["layoutSha256"]==c["layoutSha256"] and b["screenshotSha256"]==c["screenshotSha256"]
                    ok=same and all(x["stable"] and x["fontsLoaded"]>0 and not x["issues"] for x in (b,c))
                    row={"page":p,"theme":theme,"baseline":b,"candidate":c,"equal":same,"pass":ok}
                    if not same:
                        again=capture(browser,old,p,args.width,args.height,theme,out/(key+"-baseline-repeat.png"))
                        row["baselineRepeat"]=again
                        row["baselineRepeatEqual"]=b["screenshotSha256"]==again["screenshotSha256"] and b["layoutSha256"]==again["layoutSha256"]
                        crepeat=capture(browser,new,p,args.width,args.height,theme,out/(key+"-candidate-repeat.png"))
                        row["candidateRepeat"]=crepeat
                        row["candidateRepeatEqual"]=c["screenshotSha256"]==crepeat["screenshotSha256"] and c["layoutSha256"]==crepeat["layoutSha256"]
                        row["pixelDiagnostics"]=pixel_diagnostics(out/(key+"-baseline.png"),out/(key+"-candidate.png"))
                    rows.append(row);print("R27_PARITY_PAIR "+json.dumps(row),flush=True)
            browser.close()
    r={"width":args.width,"height":args.height,"expected":16,"pairs":len(rows),"passed":sum(x["pass"] for x in rows),"source":subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT,text=True).strip(),"baseline":BASE}
    (out/"parity-report.json").write_text(json.dumps({"summary":r,"rows":rows},indent=2)+"\n")
    print("R27_PARITY_RESULT "+json.dumps(r),flush=True)
    if r["passed"]!=16:raise SystemExit(1)
if __name__=="__main__":main()

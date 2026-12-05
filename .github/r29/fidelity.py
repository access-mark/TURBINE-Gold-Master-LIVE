"""R29 responsive-image selection, geometry and repeatable viewport evidence.
Manual crop review is required; resized image pixels are intentionally different."""
import argparse,importlib.util,json,subprocess,tarfile,tempfile
from contextlib import ExitStack
from pathlib import Path
from hashlib import sha256
from PIL import Image,ImageChops,ImageStat
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[2]
BASE="954fe59f25773aefd4ed79d2645695a0f1fb97bf"
spec=importlib.util.spec_from_file_location("r27parity",ROOT/".github/r27/visual_parity.py")
v=importlib.util.module_from_spec(spec);spec.loader.exec_module(v)
PAGES=("index.html","founding-500.html","industry-05.html","journeys.html","roles/architect.html")
PROFILES={"desktop":(1920,1080,1),"mobile":(390,844,2),"mobile-hidpi":(430,932,3),"desktop-hidpi":(1440,900,3)}
WIDTHS={"logo-dark-transparent.webp":716,"logo-light-transparent.webp":1382,"today-dark.webp":1440,"logo-dark-transparent-r29-360.webp":360,"logo-light-transparent-r29-360.webp":360,"today-dark-r29-720.webp":720}
LAYOUT="""()=>Array.from(document.querySelectorAll('body *')).filter(e=>{const r=e.getBoundingClientRect();return r.width>0&&r.height>0&&getComputedStyle(e).visibility!=='hidden'}).map(e=>{const r=e.getBoundingClientRect(),s=getComputedStyle(e);return [e.tagName,e.id,e.getAttribute('class'),[r.x,r.y,r.width,r.height],s.fontFamily,s.fontSize,s.fontWeight,s.lineHeight,s.color,s.backgroundColor]})"""
IMAGES="""()=>Array.from(document.images).filter(e=>{const r=e.getBoundingClientRect();return r.width>0&&r.height>0&&getComputedStyle(e).visibility!=='hidden'}).map(e=>{const r=e.getBoundingClientRect();return {src:new URL(e.currentSrc||e.src).pathname.split('/').pop(),fallback:e.getAttribute('src').split('/').pop(),width:r.width,height:r.height,complete:e.complete&&e.naturalWidth>0,alt:e.alt,rect:[r.x,r.y,r.width,r.height]}})"""
class ProfileBrowser:
    def __init__(self,browser,dpr):self.browser=browser;self.dpr=dpr
    def new_context(self,**kwargs):
        kwargs["device_scale_factor"]=self.dpr
        return self.browser.new_context(**kwargs)
def capture(pw,origin,page,theme,profile,out,key,inputs):
    w,h,dpr=profile;browser=pw.chromium.launch(headless=True);context=None
    try:
        context,errors,blocked,bad,font=v.qa.make_context(ProfileBrowser(browser,dpr),origin,w,h,theme)
        seen={};font_errors=[];context.route(v.FONT_URL,inputs.handler(seen,font_errors))
        p=context.new_page();stable=v.qa.ready(p,origin,page)
        p.evaluate("""async()=>{await document.fonts.ready;await new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))}""")
        p.screenshot(animations="disabled");p.wait_for_timeout(250)
        layout=p.evaluate(LAYOUT);images=p.evaluate(IMAGES);metrics=p.evaluate(v.qa.METRICS)
        img=p.screenshot(path=str(out/(key+".png")),animations="disabled")
        p.wait_for_timeout(250);repeat=p.screenshot(animations="disabled");layout_repeat=p.evaluate(LAYOUT)
        if img!=repeat:(out/(key+"-unstable.png")).write_bytes(repeat)
        crops={}
        for label,selector in (("brand","header .brand-mark img:visible"),("hero",'main img[src$="today-dark.webp"]:visible')):
            loc=p.locator(selector).first
            if loc.count():
                data=loc.screenshot(path=str(out/(key+"-"+label+".png")),animations="disabled")
                crops[label]={"sha256":sha256(data).hexdigest(),"file":key+"-"+label+".png"}
        return {"stable":stable and img==repeat and layout==layout_repeat,"layout":layout,"images":images,"documentSize":metrics["documentSize"],"fontsLoaded":metrics["loadedDMFaces"],"fontInputs":seen,"issues":errors+blocked+bad+font+font_errors,"sha256":sha256(img).hexdigest(),"crops":crops}
    finally:
        if context is not None:context.close()
        browser.close()
def geometry(b,c):
    if len(b)!=len(c):return {"sameStructure":False,"maxDeltaCssPx":None}
    same=all(x[:3]==y[:3] and x[4:]==y[4:] for x,y in zip(b,c))
    delta=max((abs(i-j) for x,y in zip(b,c) for i,j in zip(x[3],y[3])),default=0)
    return {"sameStructure":same,"maxDeltaCssPx":round(delta,5)}
def crop_diff(a,b):
    with Image.open(a) as x,Image.open(b) as y:
        if x.size!=y.size:return {"sizes":[list(x.size),list(y.size)],"requiresManualReview":True}
        diff=ImageChops.difference(x.convert("RGB"),y.convert("RGB"))
        return {"size":list(x.size),"meanAbsoluteRgbDifference":round(sum(ImageStat.Stat(diff).mean)/3,4),"bounds":diff.getbbox()}
def check_images(page,theme,profile,images):
    w,h,dpr=profile;issues=[]
    for i in images:
        if not i["complete"]:issues.append(["broken image",i["src"]])
        old=i["fallback"]
        if old not in WIDTHS or (old=="today-dark.webp" and page not in PAGES[:2]):continue
        selected=i["src"]
        if selected not in WIDTHS:issues.append(["unknown selected asset",selected]);continue
        if WIDTHS[selected]+1<min(WIDTHS[old],i["width"]*dpr):issues.append(["undersampling relative to original",selected,i["width"],dpr])
        if selected!=old and not selected.startswith(old[:-5]+"-r29-"):issues.append(["wrong asset",old,selected])
    logos=[i for i in images if i["fallback"]=="logo-"+theme+"-transparent.webp"]
    if not logos:issues.append(["theme logo missing"])
    if dpr<=2 and any(i["src"]!="logo-"+theme+"-transparent-r29-360.webp" for i in logos):issues.append(["expected resized logo not selected"])
    if dpr==3 and w>=1000 and any(i["src"]!=i["fallback"] for i in logos):issues.append(["desktop high-DPI original logo not selected"])
    if page in PAGES[:2]:
        heroes=[i for i in images if i["fallback"]=="today-dark.webp"]
        if not heroes:issues.append(["Today preview absent"])
        expected="today-dark-r29-720.webp" if w==390 and dpr==2 else "today-dark.webp"
        if any(i["src"]!=expected for i in heroes):issues.append(["unexpected hero source",expected])
    return issues
def main():
    a=argparse.ArgumentParser();a.add_argument("--profile",choices=PROFILES,required=True);a.add_argument("--output",type=Path,required=True);args=a.parse_args()
    out=args.output.resolve();out.mkdir(parents=True,exist_ok=True);v.lab.require(out!=ROOT and ROOT not in out.parents,"evidence outside source")
    profile=PROFILES[args.profile];rows=[]
    with tempfile.TemporaryDirectory(prefix="r29-fidelity-") as td,ExitStack() as stack:
        base=Path(td)/"baseline";base.mkdir();archive=Path(td)/"baseline.tar"
        with archive.open("wb") as f:subprocess.run(["git","archive",BASE],cwd=ROOT,stdout=f,check=True)
        with tarfile.open(archive) as tar:tar.extractall(base,filter="data")
        old=v.lab.start_server(stack,base);new=v.lab.start_server(stack,ROOT)
        with sync_playwright() as pw:
            for page in PAGES:
                for theme in ("dark","light"):
                    key=page[:-5].replace("/","-")+"-"+theme;inputs=v.FontInputs()
                    b=capture(pw,old,page,theme,profile,out,key+"-baseline",inputs);inputs.locked=True
                    c=capture(pw,new,page,theme,profile,out,key+"-candidate",inputs)
                    g=geometry(b.pop("layout"),c.pop("layout"));issues=check_images(page,theme,profile,c["images"])
                    if not (b["stable"] and c["stable"] and b["fontsLoaded"]>0 and c["fontsLoaded"]>0 and b["fontInputs"] and b["fontInputs"]==c["fontInputs"]):issues.append(["unstable capture or unequal font inputs"])
                    if b["issues"] or c["issues"]:issues.append(["browser issues",b["issues"],c["issues"]])
                    if not g["sameStructure"] or g["maxDeltaCssPx"] is None or g["maxDeltaCssPx"]>1:issues.append(["layout geometry changed",g])
                    if b["documentSize"][0]!=c["documentSize"][0] or abs(b["documentSize"][1]-c["documentSize"][1])>1:issues.append(["document size changed",b["documentSize"],c["documentSize"]])
                    if [i["fallback"] for i in b["images"]]!=[i["fallback"] for i in c["images"]]:issues.append(["visible image inventory changed"])
                    if any(not i["complete"] for i in b["images"]):issues.append(["broken baseline image"])
                    same_sources=[i["src"] for i in b["images"]]==[i["src"] for i in c["images"]]
                    if same_sources and b["sha256"]!=c["sha256"]:issues.append(["strict viewport parity failed with identical selected sources"])
                    crop_diagnostics={}
                    for label in b["crops"].keys()&c["crops"].keys():
                        crop_diagnostics[label]=crop_diff(out/b["crops"][label]["file"],out/c["crops"][label]["file"])
                    row={"page":page,"theme":theme,"profile":args.profile,"baseline":b,"candidate":c,"geometry":g,"sameImageSources":same_sources,"cropDiagnostics":crop_diagnostics,"fontReceipts":inputs.receipts(),"issues":issues,"pass":not issues}
                    rows.append(row);print("R29_FIDELITY_PAIR "+json.dumps(row),flush=True)
    result={"source":subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT,text=True).strip(),"baseline":BASE,"profile":args.profile,"expected":10,"passed":sum(x["pass"] for x in rows),"manualReview":"Required: compare captured image crops for legibility, colour and transparency before merge."}
    (out/"fidelity.json").write_text(json.dumps({"summary":result,"rows":rows},indent=2)+"\n")
    print("R29_FIDELITY_RESULT "+json.dumps(result),flush=True)
    if len(rows)!=10 or result["passed"]!=10:raise SystemExit(1)
if __name__=="__main__":main()

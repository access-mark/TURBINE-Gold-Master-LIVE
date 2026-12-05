"""R27 responsive image investigation. Scratch files only; never publish generated variants."""
from contextlib import ExitStack
from pathlib import Path
from hashlib import sha256
from PIL import Image
from playwright.sync_api import sync_playwright
import argparse
import importlib.util
import json
import re
import shutil
import statistics
import subprocess
import tempfile
import tarfile

ROOT=Path(__file__).resolve().parents[2]
spec=importlib.util.spec_from_file_location("r26lab",ROOT/".github/r26/performance_lab.py")
lab=importlib.util.module_from_spec(spec);spec.loader.exec_module(lab)
BASE="954fe59f25773aefd4ed79d2645695a0f1fb97bf"
PAGES=["index.html","founding-500.html","industry-05.html"]
lab.OBS=lab.OBS.replace("tag:e.element.tagName,id:e.element.id,cls:String(e.element.className||'').slice(0,100)","tag:e.element.tagName,id:e.element.id,cls:String(e.element.className||'').slice(0,100),src:e.element.currentSrc?new URL(e.element.currentSrc).pathname:null,naturalWidth:e.element.naturalWidth||null,rect:[e.element.getBoundingClientRect().width,e.element.getBoundingClientRect().height]")
lab.OBS=lab.OBS.replace("store.shifts.push({time:e.startTime,value:e.value})","store.shifts.push({time:e.startTime,value:e.value,sources:(e.sources||[]).map(s=>({tag:s.node?.nodeName,id:s.node?.id||'',cls:String(s.node?.className||'').slice(0,100),previous:[s.previousRect.x,s.previousRect.y,s.previousRect.width,s.previousRect.height],current:[s.currentRect.x,s.currentRect.y,s.currentRect.width,s.currentRect.height]}))})")
lab.READ=lab.READ.replace("lcpElement:r.lcpElement,cls,","lcpElement:r.lcpElement,cls,shiftSources:r.shifts,selectedImages:images.map(i=>({src:new URL(i.currentSrc||i.src).pathname,naturalWidth:i.naturalWidth,width:i.getBoundingClientRect().width,height:i.getBoundingClientRect().height})),")
lab.require("shiftSources:r.shifts" in lab.READ and "naturalWidth:e.element.naturalWidth" in lab.OBS,"instrumentation target changed")

def screenshot_pairs(browser,origins,profile,out):
    # Capture actual viewport images and visible brand/product elements without modifying source.
    evidence=[]
    for path in PAGES[:2]:
        for theme in ("dark","light"):
            for variant,origin in origins.items():
                c=browser.new_context(viewport={"width":profile["width"],"height":profile["height"]},device_scale_factor=profile["dpr"],is_mobile=profile["mobile"],has_touch=profile["mobile"],reduced_motion="reduce",locale="en-ZA",service_workers="block")
                def route(r):
                    from urllib.parse import urlsplit
                    u=urlsplit(r.request.url)
                    if r.request.method in ("GET","HEAD") and (r.request.url.startswith(origin+"/") or (u.scheme=="https" and u.hostname in lab.FONT_HOSTS)):r.continue_()
                    else:r.abort()
                c.route("**/*",route)
                c.add_init_script("localStorage.setItem('turbine-theme',"+json.dumps(theme)+")")
                try:
                    p=c.new_page();p.goto(origin+"/"+path,wait_until="load",timeout=45000)
                    p.evaluate("async()=>{await document.fonts.ready;await Promise.all([...document.images].filter(i=>i.getBoundingClientRect().width>0&&i.getBoundingClientRect().top<innerHeight).map(i=>i.decode().catch(()=>{})))}")
                    p.wait_for_timeout(300)
                    name=path[:-5]+"-"+theme+"-"+variant+".png"
                    img=p.screenshot(path=str(out/name),animations="disabled")
                    evidence.append({"page":path,"theme":theme,"variant":variant,"screenshot":name,"sha256":sha256(img).hexdigest()})
                    for label,locator in (("brand",p.locator("header .brand-mark img:visible").first),("hero",p.locator('main img[src$="today-dark.webp"]:visible').first)):
                        if locator.count():
                            loc=locator.screenshot(path=str(out/(name[:-4]+"-"+label+".png")),animations="disabled")
                finally:c.close()
    return evidence

def main():
    a=argparse.ArgumentParser();a.add_argument("--profile",choices=lab.PROFILES,required=True);a.add_argument("--output",type=Path,required=True)
    args=a.parse_args();out=args.output.resolve();out.mkdir(parents=True,exist_ok=True)
    lab.require(out!=ROOT and ROOT not in out.parents,"evidence outside source")
    profile=lab.PROFILES[args.profile];rows=[]
    with tempfile.TemporaryDirectory(prefix="r27-images-") as td,ExitStack() as stack:
        stage=Path(td)/"baseline";stage.mkdir()
        archive=Path(td)/"baseline.tar"
        with archive.open("wb") as f:subprocess.run(["git","archive",BASE],cwd=ROOT,stdout=f,check=True)
        with tarfile.open(archive) as tar:tar.extractall(stage,filter="data")
        assets=[]
        origins={"font-only":lab.start_server(stack,stage),"responsive-images":lab.start_server(stack,ROOT)}
        with sync_playwright() as pw:
            browser=pw.chromium.launch(headless=True)
            for path in PAGES:
                for theme in ("dark","light"):
                    for repeat in range(3):
                        order=list(origins) if repeat%2==0 else list(reversed(origins))
                        for v in order:
                            row={"page":path,"theme":theme,"variant":v,"repeat":repeat+1}
                            try:row["metrics"]=lab.one(browser,origins[v],path,profile,theme)
                            except Exception as e:row["error"]=str(e)
                            rows.append(row)
                            print("R27_LOAD "+json.dumps(row),flush=True)
            screenshots=screenshot_pairs(browser,origins,profile,out)
            browser.close()
    summary=[];issues=[]
    for p in PAGES:
        for theme in ("dark","light"):
            v={}
            for k in ("font-only","responsive-images"):
                samples=[r["metrics"] for r in rows if r["page"]==p and r["theme"]==theme and r["variant"]==k and r.get("metrics",{}).get("valid")]
                v[k]={"valid":len(samples),"median":{key:round(statistics.median(s[key] for s in samples),3) if samples else None for key in ("lcpMs","fcpMs","cls","encodedNetworkBytes","observedLongTaskBlockingMs")},"imageBytesMedian":round(statistics.median(s["encodedBytesByResourceType"].get("Image",0) for s in samples)) if samples else None,"lcpElements":[s["lcpElement"] for s in samples]}
            b,c=v["font-only"],v["responsive-images"]
            if b["valid"]!=3 or c["valid"]!=3:issues.append([p,theme,"invalid samples"])
            else:
                saving=1-c["imageBytesMedian"]/b["imageBytesMedian"] if b["imageBytesMedian"] else 0
                if saving<.40:issues.append([p,theme,"image reduction below 40%",saving])
                if c["median"]["cls"]>.05 or c["median"]["cls"]>b["median"]["cls"]+.005:issues.append([p,theme,"CLS gate"])
                if args.profile=="mobile" and p in PAGES[:2] and c["median"]["lcpMs"]>=2000:issues.append([p,theme,"mobile LCP gate"])
                selected=[r["metrics"] for r in rows if r["page"]==p and r["theme"]==theme and r["variant"]=="responsive-images" and r.get("metrics",{}).get("valid")]
                logo="logo-"+theme+"-transparent-r29-360.webp"
                if any(not any(i["src"].endswith("/"+logo) for i in m["selectedImages"]) for m in selected):issues.append([p,theme,"logo source"])
                if p in PAGES[:2]:
                    hero="today-dark-r29-720.webp" if args.profile=="mobile" else "today-dark.webp"
                    if any(not any(i["src"].endswith("/"+hero) for i in m["selectedImages"]) for m in selected):issues.append([p,theme,"hero source"])
            summary.append({"page":p,"theme":theme,**v})
    result={"profile":args.profile,"source":subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT,text=True).strip(),"expectedLoads":36,"validLoads":sum(bool(r.get("metrics",{}).get("valid")) for r in rows),"baseline":BASE,"issues":issues,"pages":summary,"screenshots":screenshots,"scope":"Actual R29 candidate vs deployed baseline. Laboratory medians; not field CWV."}
    (out/"image-experiment.json").write_text(json.dumps({"summary":result,"rows":rows},indent=2)+"\n")
    print("R29_PERFORMANCE_RESULT "+json.dumps(result),flush=True)
    lab.require(not subprocess.check_output(["git","status","--porcelain"],cwd=ROOT,text=True).strip(),"working source modified")
    if result["validLoads"]!=36 or issues:raise SystemExit(1)
if __name__=="__main__":main()

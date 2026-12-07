"""All authored content-image pages, eight viewport classes, two themes, three engines."""
import argparse, functools, http.server, importlib.util, json, threading, subprocess, re
from pathlib import Path
from urllib.parse import urlsplit, unquote
from playwright.sync_api import sync_playwright
from PIL import Image
ROOT=Path(__file__).resolve().parents[2]
spec=importlib.util.spec_from_file_location("qa",ROOT/".github/r46/experience_qualification.py")
qa=importlib.util.module_from_spec(spec);spec.loader.exec_module(qa)
PROFILES=((320,900),(390,844),(768,1024),(1440,900),(1920,1080),(2560,1440),(3440,1440),(3840,2160))
def require(ok,msg):
    if not ok:raise AssertionError(msg)
def media_pages():
    pages=[]
    for f in sorted(list(ROOT.glob("*.html"))+list((ROOT/"roles").glob("*.html"))):
        s=f.read_text(encoding="utf-8")
        m=re.search(r"<main\b[\s\S]*?</main>",s,re.I)
        if m and re.search(r"<img\b",m.group(0),re.I):pages.append(f.relative_to(ROOT).as_posix())
    return pages
GEOMETRY="""()=>Array.from(document.querySelectorAll('main img')).map(i=>{
  const r=i.getBoundingClientRect(),s=getComputedStyle(i),frame=i.closest('.screen,.f500-exec-product,.f500-kit-art,.f500-art-panel,.f500-kit-details figure,.f500-exec-emblem'),f=frame?.getBoundingClientRect(),a=i.closest('a'),ar=a?.getBoundingClientRect(),article=i.closest('.article');
  const cap=frame?.matches('.screen')?(frame.matches('.gallery .screen')&&i.getAttribute('width')==='390'&&i.getAttribute('height')==='844'?412:article?1000:1100):frame?.matches('.f500-kit-art,.f500-art-panel')?768:frame?.matches('.f500-kit-details figure')?265:1100;
  return {src:i.getAttribute('src'),current:i.currentSrc,visible:r.width>0&&r.height>0&&s.visibility!=='hidden'&&s.display!=='none',decoded:i.complete&&i.naturalWidth>0,rect:[r.left,r.top,r.width,r.height],frame:f?[f.left,f.top,f.width,f.height]:null,cap,fit:s.objectFit,screen:frame?.matches('.screen')||false,portrait:i.getAttribute('width')==='390'&&i.getAttribute('height')==='844',link:a?.getAttribute('href')||null,linkWidth:ar?.width||null,alt:i.alt,sourceWidth:Number(i.getAttribute('width')),sourceHeight:Number(i.getAttribute('height'))};
})"""
def case(browser,origin,path,w,h,theme,out):
    row={"page":path,"viewport":[w,h],"theme":theme,"pass":False}
    c,errors,blocked,bad,font=qa.make_context(browser,origin,w,h,theme)
    p=c.new_page()
    try:
        require(qa.ready(p,origin,path),"unstable page")
        p.evaluate("""async()=>{for(const d of document.querySelectorAll('main details'))if(d.querySelector('img'))d.open=true;for(const i of document.querySelectorAll('main img'))i.loading='eager';await Promise.all([...document.querySelectorAll('main img')].map(i=>i.decode().catch(()=>{})));await document.fonts.ready}""")
        rows=p.evaluate(GEOMETRY);row["images"]=rows
        require(rows and any(x["visible"] for x in rows),"no visible content images")
        for x in rows:
            if not x["visible"]:continue
            l,t,iw,ih=x["rect"]
            require(x["decoded"] and x["alt"],"decode or alt "+str(x))
            require(l>=-1 and l+iw<=w+1 and iw<=1101,"viewport or image envelope "+str(x))
            if x["frame"]:
                fl,ft,fw,fh=x["frame"]
                require(fw<=x["cap"]+1 and l>=fl-1 and l+iw<=fl+fw+1,"frame envelope "+str(x))
            src=ROOT/unquote(urlsplit(x["current"]).path).lstrip("/")
            require(src.is_file() and ROOT in src.resolve().parents,"asset not found "+str(x))
            if src.suffix.lower() in (".webp",".png",".jpg",".jpeg"):
                with Image.open(src) as im:sw,sh=im.size
                x["deliveredPixels"]=[sw,sh]
                scale=min(iw/sw,ih/sh) if x["fit"]=="contain" else max(iw/sw,ih/sh)
                x["effectiveRasterScale"]=scale
                require(scale<=1+1/min(sw,sh),"1x raster enlargement "+str(x))
                if x["screen"]:
                    require(abs(iw/ih-sw/sh)<.035,"screenshot or illustration distorted "+str(x))
            if x["portrait"]:require(iw<=391,"portrait enlargement "+str(x))
        require(not(errors or blocked or bad or font),"browser/request issues "+str((errors,blocked,bad,font)))
        if path=="why-turbine.html" and w in (390,1920,3440,3840):
            p.locator('figure[data-r64-artwork="difference"]').screenshot(path=str(out/f"why-turbine-{w}-{theme}.png"),animations="disabled")
        if path=="experience.html" and w in (390,1920,3440):
            p.locator('.gallery').first.screenshot(path=str(out/f"experience-{w}-{theme}.png"),animations="disabled")
        row["pass"]=True
    except Exception as e:row["error"]=str(e)
    finally:c.close()
    return row
def main():
    a=argparse.ArgumentParser();a.add_argument("--engine",choices=("chromium","firefox","webkit"),required=True);a.add_argument("--output",type=Path,required=True);args=a.parse_args()
    out=args.output.resolve();require(out!=ROOT and ROOT not in out.parents,"evidence outside source");out.mkdir(parents=True,exist_ok=True)
    pages=media_pages()
    require({"why-turbine.html","experience.html","index.html","founding-500.html","trade-partnerships.html"}<=set(pages),"incomplete page inventory")
    rows=[]
    with http.server.ThreadingHTTPServer(("127.0.0.1",0),functools.partial(qa.Handler,directory=str(ROOT))) as server:
        threading.Thread(target=server.serve_forever,daemon=True).start()
        origin="http://127.0.0.1:"+str(server.server_port)
        try:
            with sync_playwright() as pw:
                b=getattr(pw,args.engine).launch(headless=True)
                for path in pages:
                    for w,h in PROFILES:
                        for theme in ("dark","light"):
                            r=case(b,origin,path,w,h,theme,out);rows.append(r)
                            print("R65H_MEDIA_CASE "+json.dumps({k:v for k,v in r.items() if k!="images"}),flush=True)
                b.close()
        finally:server.shutdown()
    report={"source":subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT,text=True).strip(),"engine":args.engine,"pages":pages,"expected":len(pages)*len(PROFILES)*2,"passed":sum(r["pass"] for r in rows),"visibleImageChecks":sum(sum(i["visible"] for i in r.get("images",[])) for r in rows),"failures":[r for r in rows if not r["pass"]],"scope":"Authored raster content images, visible default and disclosed media, 1x native pixel and aspect-ratio limits; no subjective or physical-device acceptance."}
    (out/"media.json").write_text(json.dumps({"report":report,"rows":rows},indent=2))
    print("R65H_MEDIA_RESULT "+json.dumps({k:v for k,v in report.items() if k!="failures"}),flush=True)
    require(report["passed"]==report["expected"],"media geometry qualification incomplete")
if __name__=="__main__":main()

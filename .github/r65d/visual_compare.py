"""R65D: actual before/after browser screenshots with measured side-edge pixel change."""
import argparse, functools, http.server, importlib.util, io, json, subprocess, tarfile, tempfile, threading
from contextlib import ExitStack
from pathlib import Path
from PIL import Image, ImageChops, ImageDraw
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[2]
BASE="2ea09a328654e715d85f06b5b63a294a0f558378"
spec=importlib.util.spec_from_file_location("qa",ROOT/".github/r46/experience_qualification.py")
qa=importlib.util.module_from_spec(spec);spec.loader.exec_module(qa)
PAGES={"index.html":".f500-exec-hero","product-stack.html":".page-hero","trade-partnerships.html":".page-hero","guide.html":".page-hero"}
def require(ok,msg):
    if not ok:raise AssertionError(msg)
def start(stack,root):
    server=stack.enter_context(http.server.ThreadingHTTPServer(("127.0.0.1",0),functools.partial(qa.Handler,directory=str(root))))
    threading.Thread(target=server.serve_forever,daemon=True).start()
    stack.callback(server.shutdown)
    return "http://127.0.0.1:"+str(server.server_port)
def capture(browser,origin,path,selector,w,h,theme,out,prefix):
    c,errors,blocked,bad,font=qa.make_context(browser,origin,w,h,theme)
    try:
        p=c.new_page()
        require(qa.ready(p,origin,path),"unstable render "+path)
        p.evaluate("()=>window.scrollTo({top:0,behavior:'instant'})")
        hero=p.locator(selector)
        require(hero.count()==1,"missing or duplicate hero "+path)
        size=hero.bounding_box()
        require(size is not None and size["width"]>=w-2,"hero width "+path)
        p.screenshot(path=str(out/(prefix+"-viewport.png")),animations="disabled",timeout=30000)
        data=hero.screenshot(path=str(out/(prefix+"-hero.png")),animations="disabled",timeout=30000)
        require(not(errors or blocked or bad or font),"browser/request issues "+str((errors,blocked,bad,font)))
        return Image.open(io.BytesIO(data)).convert("RGB")
    finally:c.close()
def compare(before,after,out,prefix):
    require(abs(before.width-after.width)<=1 and abs(before.height-after.height)<=1,"hero geometry changed "+prefix)
    w,h=min(before.width,after.width),min(before.height,after.height)
    b=before.crop((0,0,w,h));a=after.crop((0,0,w,h))
    band=max(4,min(12,w//40)); top=8; bottom=max(top+1,min(h-8,h//2))
    changes=[]
    for box in ((2,top,2+band,bottom),(w-2-band,top,w-2,bottom)):
        diff=ImageChops.difference(b.crop(box),a.crop(box))
        changes.append(sum(max(px)>=8 for px in diff.getdata())/(diff.width*diff.height))
    require(max(changes)>=.25,"insufficient visible edge change "+prefix+" "+str(changes))
    b.thumbnail((1050,900));a.thumbnail((1050,900))
    sheet=Image.new("RGB",(b.width+a.width+24,max(b.height,a.height)+34),(10,22,34))
    sheet.paste(b,(0,34));sheet.paste(a,(b.width+24,34))
    draw=ImageDraw.Draw(sheet);draw.text((8,10),"BEFORE / R65C-P3",fill="white");draw.text((b.width+32,10),"CANDIDATE / R65D",fill="white")
    sheet.save(out/(prefix+"-comparison.png"))
    return changes
def main():
    p=argparse.ArgumentParser();p.add_argument("--output",type=Path,required=True);args=p.parse_args()
    out=args.output.resolve();require(out!=ROOT and ROOT not in out.parents,"external evidence required");out.mkdir(parents=True,exist_ok=True)
    rows=[]
    with tempfile.TemporaryDirectory(prefix="r65d-before-") as td,ExitStack() as stack:
        root=Path(td)/"source";root.mkdir();archive=Path(td)/"source.tar"
        with archive.open("wb") as f:subprocess.run(["git","archive",BASE],cwd=ROOT,stdout=f,check=True)
        with tarfile.open(archive) as tar:tar.extractall(root,filter="data")
        origins={"before":start(stack,root),"after":start(stack,ROOT)}
        with sync_playwright() as pw:
            browser=pw.chromium.launch(headless=True)
            for path,selector in PAGES.items():
                for w,h in ((1920,1080),(390,844)):
                    for theme in ("dark","light"):
                        prefix=f"{path[:-5]}-{w}-{theme}"
                        row={"page":path,"viewport":[w,h],"theme":theme,"pass":False}
                        try:
                            images={v:capture(browser,o,path,selector,w,h,theme,out,prefix+"-"+v) for v,o in origins.items()}
                            row["changedEdgePixelFraction"]=compare(images["before"],images["after"],out,prefix)
                            row["pass"]=True
                        except Exception as e:row["error"]=str(e)
                        rows.append(row);print("R65D_VISUAL "+json.dumps(row),flush=True)
                        (out/"visual-results.json").write_text(json.dumps(rows,indent=2))
            browser.close()
    require(len(rows)==16 and all(x["pass"] for x in rows),"visual comparison incomplete")
if __name__=="__main__":main()

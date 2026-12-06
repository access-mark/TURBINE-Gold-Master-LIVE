"""Read-only R65D-P4 font provenance diagnostic. Not a release acceptance gate."""
import argparse, hashlib, importlib.util, io, json, re, subprocess, tarfile, tempfile
from contextlib import ExitStack
from pathlib import Path
from PIL import Image
from playwright.sync_api import sync_playwright

ROOT=Path(__file__).resolve().parents[2]
DEPLOYED="942c82212ba523a425d9cd8a6aaf9e9fa43800cd"
spec=importlib.util.spec_from_file_location("visual",ROOT/".github/r65d/visual_compare.py")
visual=importlib.util.module_from_spec(spec);spec.loader.exec_module(visual)
manifest=json.loads((ROOT/".github/r65d/FONT_DELIVERY.json").read_text())
CSS_URL="https://fonts.googleapis.com/css2?family=DM+Sans:wght@300;400;500;600&display=swap"
CSS_BYTES=(ROOT/".github/r65d/REFERENCE_FONT.css").read_bytes()
pinned={CSS_URL:("text/css; charset=utf-8",CSS_BYTES)}
for asset in manifest["assets"]:
    body=(ROOT/asset["path"]).read_bytes()
    assert hashlib.sha256(body).hexdigest()==asset["sha256"],asset["path"]
    pinned[asset["url"]]=("font/woff2",body)
LATIN=next(a for a in manifest["assets"] if a["subset"]=="latin")
EXPECTED=hashlib.sha256(pinned[LATIN["url"]][1]).hexdigest()
CSS_HASH=hashlib.sha256(CSS_BYTES).hexdigest()
ALLOWED={".github/r65d/font_provenance_diagnostic.py",".github/workflows/r65d-font-provenance-diagnostic.yml"}

def capture(browser,origin,path,selector,w,h,theme,mode,out,prefix):
    ctx,errors,blocked,bad,font_errors=visual.qa.make_context(browser,origin,w,h,theme)
    responses=[];failed=[]
    try:
        if mode=="pinned":
            for url,(mime,body) in pinned.items():
                ctx.route(re.compile("^"+re.escape(url)+"$"),lambda r,mime=mime,body=body:r.fulfill(status=200,content_type=mime,body=body,headers={"access-control-allow-origin":"*","cache-control":"no-store"}))
        page=ctx.new_page()
        page.on("response",lambda r:responses.append(r) if ("fonts.googleapis.com" in r.url or "fonts.gstatic.com" in r.url or "/assets/fonts/" in r.url) else None)
        page.on("requestfailed",lambda r:failed.append({"url":r.url,"failure":r.failure}))
        visual.require(visual.qa.ready(page,origin,path),"unstable render "+path)
        fonts=page.evaluate("""async()=>{
          const samples=['Everything connects around your business.','One connected operating environment, from your first customer enquiry to your final payment.','Start with my business'];
          const loads=await Promise.all([300,400,500,600].map(w=>document.fonts.load(w+' 17px "DM Sans"',samples.join(' '))));
          await document.fonts.ready;
          const canvas=document.createElement('canvas'),ctx=canvas.getContext('2d');
          const widths=[400,500,600].flatMap(w=>[17,32,40].flatMap(size=>samples.map(t=>{ctx.font=w+' '+size+'px "DM Sans"';return ctx.measureText(t).width})));
          return {widths,loads:loads.map(x=>x.map(f=>({weight:f.weight,status:f.status}))),faces:[...document.fonts].filter(f=>f.family.replace(/["']/g,'')==='DM Sans').map(f=>({weight:f.weight,status:f.status,unicodeRange:f.unicodeRange})),resources:performance.getEntriesByType('resource').map(r=>r.name).filter(x=>x.includes('fonts.googleapis.com')||x.includes('fonts.gstatic.com')||x.includes('/assets/fonts/'))};
        }""")
        receipts=[]
        for r in responses:
            row={"url":r.url,"status":r.status}
            try:
                body=r.body();row.update(bytes=len(body),sha256=hashlib.sha256(body).hexdigest())
            except Exception as e:row["receiptError"]=str(e)
            receipts.append(row)
        page.evaluate("()=>window.scrollTo({top:0,behavior:'instant'})")
        hero=page.locator(selector)
        visual.require(hero.count()==1,"hero inventory")
        size=hero.bounding_box()
        visual.require(size is not None and size["width"]>=w-2,"hero width")
        page.screenshot(path=str(out/(prefix+"-viewport.png")),animations="disabled",timeout=30000)
        data=hero.screenshot(path=str(out/(prefix+"-hero.png")),animations="disabled",timeout=30000)
        result={"fonts":fonts,"receipts":receipts,"requestFailures":failed,"pageErrors":errors,"blocked":blocked,"httpErrors":bad,"fontErrors":font_errors}
        return Image.open(io.BytesIO(data)).convert("RGB"),result
    finally:ctx.close()

def valid(data,mode):
    f=data["fonts"]
    visual.require(len(f["widths"])==27,"width inventory")
    visual.require(len(f["loads"])==4 and all(x and all(y["status"]=="loaded" for y in x) for x in f["loads"]),"unloaded DM Sans weight")
    visual.require(not any(data[k] for k in ("requestFailures","pageErrors","blocked","httpErrors","fontErrors")),"browser request issues")
    receipts=data["receipts"]
    if mode=="pinned":
        visual.require(any(r.get("sha256")==CSS_HASH and r["url"]==CSS_URL and r["status"]==200 for r in receipts),"missing pinned CSS receipt")
        visual.require(any(r.get("sha256")==EXPECTED and r["url"]==LATIN["url"] and r["status"]==200 for r in receipts),"missing pinned Latin receipt")
    elif mode=="candidate":
        visual.require(any(r.get("sha256")==EXPECTED and r["url"].endswith("/"+LATIN["path"]) and r["status"]==200 for r in receipts),"missing candidate Latin receipt")
        visual.require(not any("fonts.googleapis.com" in r["url"] or "fonts.gstatic.com" in r["url"] for r in receipts),"candidate requested external fonts")
    else:
        visual.require(any(r.get("sha256") and "fonts.gstatic.com" in r["url"] and r["status"]==200 for r in receipts),"missing remote font byte receipt")

def main():
    parser=argparse.ArgumentParser();parser.add_argument("--output",type=Path,required=True);args=parser.parse_args()
    out=args.output.resolve();visual.require(out!=ROOT and ROOT not in out.parents,"external evidence required");out.mkdir(parents=True,exist_ok=True)
    changes=set(subprocess.check_output(["git","diff","--name-only",DEPLOYED,"HEAD"],cwd=ROOT,text=True).splitlines())
    visual.require(changes==ALLOWED,"diagnostic source boundary "+str(changes))
    rows=[]
    with tempfile.TemporaryDirectory(prefix="r65d-font-reference-") as td,ExitStack() as stack:
        ref=Path(td)/"source";ref.mkdir();archive=Path(td)/"base.tar"
        with archive.open("wb") as f:subprocess.run(["git","archive",visual.BASE],cwd=ROOT,stdout=f,check=True)
        with tarfile.open(archive) as t:t.extractall(ref,filter="data")
        before=visual.start(stack,ref);after=visual.start(stack,ROOT)
        with sync_playwright() as pw:
            browser=pw.chromium.launch(headless=True)
            cases=[(p,s,w,h,t,"pinned",1) for p,s in visual.PAGES.items() for w,h in ((1920,1080),(390,844)) for t in ("dark","light")]
            cases += [("guide.html",visual.PAGES["guide.html"],390,844,t,"remote",n) for t in ("dark","light") for n in range(1,6)]
            for path,selector,w,h,theme,mode,n in cases:
                prefix=f"{path[:-5]}-{w}-{theme}-{mode}-{n}"
                row={"page":path,"viewport":[w,h],"theme":theme,"mode":mode,"repeat":n,"pass":False}
                try:
                    a,ad=capture(browser,before,path,selector,w,h,theme,mode,out,prefix+"-before");row["before"]=ad
                    b,bd=capture(browser,after,path,selector,w,h,theme,"candidate",out,prefix+"-after");row["after"]=bd
                    row["fontWidthMaxDeltaPx"]=max(abs(x-y) for x,y in zip(ad["fonts"]["widths"],bd["fonts"]["widths"]))
                    valid(ad,mode);valid(bd,"candidate")
                    visual.require(row["fontWidthMaxDeltaPx"]<=1,"typography width regression "+str(row["fontWidthMaxDeltaPx"]))
                    row["changedEdgePixelFraction"]=visual.compare(a,b,out,prefix)
                    row["pass"]=True
                except Exception as e:row["error"]=str(e)
                rows.append(row)
                print("R65D_PROVENANCE "+json.dumps({"case":prefix,"pass":row["pass"],"fontWidthMaxDeltaPx":row.get("fontWidthMaxDeltaPx"),"beforeReceipts":row.get("before",{}).get("receipts"),"afterReceipts":row.get("after",{}).get("receipts"),"error":row.get("error")}),flush=True)
                (out/"results.json").write_text(json.dumps(rows,indent=2))
            browser.close()
    pinned_rows=[r for r in rows if r["mode"]=="pinned"]
    remote_rows=[r for r in rows if r["mode"]=="remote"]
    summary={"scope":"DIAGNOSTIC_ONLY_NOT_RELEASE_ACCEPTANCE","expectedLatinSha256":EXPECTED,"expectedCssSha256":CSS_HASH,"pinnedPassed":sum(r["pass"] for r in pinned_rows),"pinnedTotal":len(pinned_rows),"remotePassed":sum(r["pass"] for r in remote_rows),"remoteTotal":len(remote_rows)}
    (out/"summary.json").write_text(json.dumps(summary,indent=2));print("R65D_PROVENANCE_SUMMARY "+json.dumps(summary),flush=True)
    visual.require(len(remote_rows)==10 and len(pinned_rows)==16 and all(r["pass"] for r in pinned_rows),"pinned diagnostic incomplete; remote observations are not waived release failures")

if __name__=="__main__":main()

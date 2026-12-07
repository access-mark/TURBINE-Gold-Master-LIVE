"""Re-use accepted homepage media and native-link tests; verify actual responsive placement."""
import argparse,functools,http.server,importlib.util,json,threading,subprocess
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[2]
spec=importlib.util.spec_from_file_location("home",ROOT/".github/r65i/homepage.py")
home=importlib.util.module_from_spec(spec);spec.loader.exec_module(home)
media=home.media
qa=home.qa
def placement(browser,origin,w,h,theme,out):
    c,errors,blocked,bad,font=qa.make_context(browser,origin,w,h,theme)
    p=c.new_page()
    try:
        assert qa.ready(p,origin,"index.html"),"page readiness"
        grid=p.locator("#r15-product-hero > .hero-grid--media-first")
        assert grid.count()==1,"hero grid"
        data=grid.evaluate("""e=>{
          const copy=e.querySelector(':scope > div'),figure=e.querySelector(':scope > figure'),r=n=>{const b=n.getBoundingClientRect();return {left:b.left,right:b.right,top:b.top,bottom:b.bottom,width:b.width}};
          return {copy:r(copy),image:r(figure),sourceCopyFirst:e.firstElementChild===copy,tracks:getComputedStyle(e).gridTemplateColumns};
        }""")
        a,b=data["copy"],data["image"]
        assert data["sourceCopyFirst"],"reading order changed"
        if w>1120:
            assert b["right"]<=a["left"]+1 and abs(a["top"]-b["top"])<=1,"desktop composition "+str(data)
        else:
            assert a["bottom"]<=b["top"]+1,"narrow composition "+str(data)
        assert min(a["left"],b["left"])>=-1 and max(a["right"],b["right"])<=w+1,"overflow"
        if w in (390,1920,3440):
            p.locator("#r15-product-hero").screenshot(path=str(out/f"hero-{w}-{theme}.png"),animations="disabled",timeout=30000)
        assert not(errors or blocked or bad or font),"browser/request errors "+str((errors,blocked,bad,font))
        return {"pass":True,"geometry":data}
    except Exception as e:return {"pass":False,"error":str(e)}
    finally:c.close()
def main():
    a=argparse.ArgumentParser();a.add_argument("--engine",required=True,choices=("chromium","firefox","webkit"));a.add_argument("--output",required=True,type=Path);args=a.parse_args()
    out=args.output.resolve();out.mkdir(parents=True,exist_ok=True);rows=[];visuals=[];placements=[]
    with http.server.ThreadingHTTPServer(("127.0.0.1",0),functools.partial(qa.Handler,directory=str(ROOT))) as server:
        threading.Thread(target=server.serve_forever,daemon=True).start()
        origin="http://127.0.0.1:"+str(server.server_port)
        try:
            with sync_playwright() as pw:
                b=getattr(pw,args.engine).launch(headless=True)
                for w,h in (*media.PROFILES,(1120,900),(1121,900)):
                    for theme in ("dark","light"):
                        row=media.case(b,origin,"index.html",w,h,theme,out);rows.append(row)
                        pos={"viewport":[w,h],"theme":theme,**placement(b,origin,w,h,theme,out)};placements.append(pos)
                        print("R65K_PLACEMENT "+json.dumps(pos),flush=True)
                        if w in (390,1920,3440):
                            v={"viewport":[w,h],"theme":theme,**home.visual(b,origin,w,h,theme,out)};visuals.append(v)
                            print("R65K_LINKS "+json.dumps(v),flush=True)
                b.close()
        finally:server.shutdown()
    result={"source":subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT,text=True).strip(),"engine":args.engine,"mediaExpected":20,"mediaPassed":sum(r["pass"] for r in rows),"placementExpected":20,"placementPassed":sum(r["pass"] for r in placements),"visualExpected":6,"visualPassed":sum(r["pass"] for r in visuals),"linksPassed":sum(r.get("fullSizeLinks",0) for r in visuals),"mediaFailures":[r for r in rows if not r["pass"]],"placementFailures":[r for r in placements if not r["pass"]],"visualFailures":[r for r in visuals if not r["pass"]]}
    (out/"report.json").write_text(json.dumps({"summary":result,"media":rows,"placement":placements,"visual":visuals},indent=2))
    print("R65K_RESULT "+json.dumps(result),flush=True)
    assert result["mediaPassed"]==20 and result["placementPassed"]==20 and result["visualPassed"]==6
if __name__=="__main__":main()

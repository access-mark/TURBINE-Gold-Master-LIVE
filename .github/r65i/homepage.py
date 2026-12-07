"""Targeted homepage test using the unchanged accepted media geometry harness."""
import argparse,functools,http.server,importlib.util,json,threading,subprocess
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
ROOT=Path(__file__).resolve().parents[2]
spec=importlib.util.spec_from_file_location("media",ROOT/".github/r65h/media_geometry.py")
media=importlib.util.module_from_spec(spec);spec.loader.exec_module(media)
qa=media.qa
def require(ok,msg):
    if not ok:raise AssertionError(msg)
def visual(browser,origin,w,h,theme,out):
    c,errors,blocked,bad,font=qa.make_context(browser,origin,w,h,theme)
    p=c.new_page()
    try:
        require(qa.ready(p,origin,"index.html"),"unstable homepage")
        require(p.locator("main img").count()==8,"image count")
        require(p.locator('main img[src="assets/today-dark.webp"]').count()==1,"duplicate Today")
        require(p.locator('main img[src="assets/flow.webp"]').count()==1,"duplicate Flow")
        require(p.locator("#r15-product-hero figure[data-homepage-visual='operating-model']").count()==1,"operating illustration")
        require(p.locator('main img[src="assets/quotation.webp"]').count()==1,"quotation illustration")
        require(p.locator('main figure[data-homepage-visual="adoption"]').count()==1,"adoption illustration")
        p.screenshot(path=str(out/f"homepage-{w}-{theme}.png"),full_page=True,animations="disabled",timeout=30000)
        for selector,href in (
            ('#r15-product-hero figure a','assets/turbine-r64-operating-model.webp'),
            ('main a[href="assets/quotation.png"]','assets/quotation.png'),
            ('main figure[data-homepage-visual="adoption"] a','assets/turbine-r64-difference.webp')):
            a=p.locator(selector);expect(a).to_have_count(1);expect(a).to_have_attribute("href",href)
            if not a.is_visible():
                require(href=="assets/turbine-r64-difference.webp","unexpected hidden image link "+href)
                # Resolve the actual ancestor of this link. The former has=a filter
                # incorrectly reused a main-rooted locator inside each details node.
                d=a.locator("xpath=ancestor::details[1]")
                expect(d).to_have_count(1)
                summary=d.locator(":scope > summary")
                expect(summary).to_have_text("Explore trial setup and adoption")
                expect(d).to_have_js_property("open",False)
                summary.click()
                expect(d).to_have_js_property("open",True)
            expect(a).to_be_visible()
            with p.expect_popup() as event:a.click()
            q=event.value
            q.wait_for_load_state("load",timeout=30000)
            require(q.url==origin+"/"+href,"full-size destination")
            require(q.locator("img").first.evaluate("i=>i.complete&&i.naturalWidth>0"),"full-size image decode")
            q.close()
        require(not(errors or blocked or bad or font),"browser or request errors "+json.dumps([errors,blocked,bad,font]))
        return {"pass":True,"fullSizeLinks":3}
    except Exception as e:return {"pass":False,"error":str(e)}
    finally:c.close()
def main():
    a=argparse.ArgumentParser();a.add_argument("--engine",required=True,choices=("chromium","firefox","webkit"));a.add_argument("--output",type=Path,required=True);args=a.parse_args()
    out=args.output.resolve();out.mkdir(parents=True,exist_ok=True)
    rows=[];visuals=[]
    with http.server.ThreadingHTTPServer(("127.0.0.1",0),functools.partial(qa.Handler,directory=str(ROOT))) as server:
        threading.Thread(target=server.serve_forever,daemon=True).start()
        origin="http://127.0.0.1:"+str(server.server_port)
        try:
            with sync_playwright() as pw:
                browser=getattr(pw,args.engine).launch(headless=True)
                for w,h in media.PROFILES:
                    for theme in ("dark","light"):
                        row=media.case(browser,origin,"index.html",w,h,theme,out);rows.append(row)
                        print("R65I_HOME_MEDIA "+json.dumps({k:v for k,v in row.items() if k!="images"}),flush=True)
                        if w in (390,1920,3440):
                            v={"viewport":[w,h],"theme":theme,**visual(browser,origin,w,h,theme,out)};visuals.append(v)
                            print("R65I_HOME_VISUAL "+json.dumps(v),flush=True)
                browser.close()
        finally:server.shutdown()
    report={"source":subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT,text=True).strip(),"engine":args.engine,"mediaExpected":16,"mediaPassed":sum(r["pass"] for r in rows),"visualExpected":6,"visualPassed":sum(r["pass"] for r in visuals),"fullSizeLinksPassed":sum(r.get("fullSizeLinks",0) for r in visuals),"scope":"Homepage authored media at 1x and original R65H thresholds; screenshots captured, subjective visual acceptance separate"}
    (out/"report.json").write_text(json.dumps({"summary":report,"media":rows,"visual":visuals},indent=2))
    print("R65I_HOME_RESULT "+json.dumps(report),flush=True)
    require(report["mediaPassed"]==16 and report["visualPassed"]==6,"homepage qualification failed")
if __name__=="__main__":main()

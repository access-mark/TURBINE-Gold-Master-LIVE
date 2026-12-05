"""R46: enterprise navigation, discovery and closed commercial boundaries in three engines."""
import argparse,functools,http.server,importlib.util,json,re,subprocess,threading
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
ROOT=Path(__file__).resolve().parents[2]
spec=importlib.util.spec_from_file_location("qa",ROOT/".github/r46/experience_qualification.py")
qa=importlib.util.module_from_spec(spec);spec.loader.exec_module(qa)
PROFILES={"desktop":(1920,1080),"tablet":(768,1024),"mobile":(390,844),"reflow":(320,900)}
SENTINEL="R46_SYNTHETIC_ONLY"
def require(ok,msg):
    if not ok:raise AssertionError(msg)
def load(p,origin,path):
    require(qa.ready(p,origin,path),"unstable layout "+path)
def verify(p,theme,w,axe):
    metrics=p.evaluate(qa.METRICS)
    require(metrics["theme"]==theme,"theme")
    require(metrics["documentSize"][0]<=w+1,"horizontal overflow")
    require(not metrics["brokenVisibleImages"],"broken image")
    require(metrics["loadedDMFaces"]>0,"font not loaded")
    scan=qa.axe_scan(p,axe)
    require(not scan["violations"],"axe "+json.dumps(scan["violations"]))
    expect(p.locator('meta[name="robots"]')).to_have_attribute("content","noindex, follow")
    return {"documentSize":metrics["documentSize"],"loadedDMFaces":metrics["loadedDMFaces"],"axeViolations":len(scan["violations"]),"axeIncomplete":len(scan["incomplete"])}
def enterprise(p):
    expect(p.locator("main h1")).to_contain_text("Enterprise-scale responsibility.")
    expect(p.locator(".trial-launch")).to_have_attribute("href","#enterprise-discovery")
    require(p.locator("main form").count()==0,"enterprise form introduced")
    for key in ("enterprise-controls","enterprise-ecosystem","enterprise-discovery"):
        expect(p.locator("#"+key)).to_have_count(1)
def run_case(browser,origin,profile,theme,out,axe):
    w,h=PROFILES[profile];c,errors,blocked,bad,font=qa.make_context(browser,origin,w,h,theme);p=c.new_page()
    issues=[];checks=[];metrics={};requests=[]
    p.on("request",lambda r:requests.append({"method":r.method,"url":r.url,"body":r.post_data or ""}))
    key=profile+"-"+theme
    try:
        load(p,origin,"index.html")
        if p.locator("#menu").is_visible():
            p.locator("#menu").click()
            target=p.locator('#mobile-nav a[href="enterprise.html"]')
        else:
            p.locator(".r5-product summary").click()
            target=p.locator('.r5-product-bottom a[href="enterprise.html"]')
        expect(target).to_be_visible();target.scroll_into_view_if_needed()
        p.screenshot(path=str(out/(key+"-navigation.png")),animations="disabled")
        target.click();expect(p).to_have_url(re.compile(r"/enterprise\.html$"));enterprise(p);checks.append("native navigation")
        load(p,origin,"enterprise.html");enterprise(p)
        metrics["enterprise"]=verify(p,theme,w,axe)
        p.screenshot(path=str(out/(key+"-enterprise.png")),animations="disabled")
        p.locator("#enterprise-controls").scroll_into_view_if_needed()
        p.screenshot(path=str(out/(key+"-enterprise-controls.png")),animations="disabled")
        load(p,origin,"roles/plumber.html")
        p.locator("#website-guide-trigger").click()
        link=p.locator('#website-guide-panel a[href="../enterprise.html"]')
        expect(link).to_be_visible();link.scroll_into_view_if_needed()
        p.screenshot(path=str(out/(key+"-guide.png")),animations="disabled")
        link.click();expect(p).to_have_url(re.compile(r"/enterprise\.html$"));enterprise(p);checks.append("nested occupation guide")
        load(p,origin,"index.html")
        p.locator('input[name="business-stage-home"][value="enterprise"]').check()
        expect(p.locator("[data-stage-next]")).to_have_attribute("href","my-business.html?stage=enterprise")
        p.locator("[data-stage-next]").click()
        expect(p.locator('[data-stage-panel="enterprise"]')).to_be_visible()
        p.locator('#path-enterprise a[href="enterprise.html"]').click();expect(p).to_have_url(re.compile(r"/enterprise\.html$"));enterprise(p);checks.append("business-size chooser")
        p.locator('main a[href="pricing.html#enterprise-plan"]').first.click()
        expect(p).to_have_url(re.compile(r"/pricing\.html#enterprise-plan$"))
        expect(p.locator("#enterprise-plan")).to_contain_text("Individually scoped")
        require(p.locator("[data-price-amount]").evaluate_all("els=>els.map(e=>e.dataset.priceAmount)")==["499","599","999","2499"],"four standard prices")
        require(p.locator("#enterprise-plan [data-price-amount]").count()==0,"invented enterprise price")
        metrics["pricing"]=verify(p,theme,w,axe)
        p.locator("#enterprise-plan").scroll_into_view_if_needed();p.screenshot(path=str(out/(key+"-pricing.png")),animations="disabled")
        p.locator('main a[href="contact.html#enterprise-enquiry"]').first.click()
        expect(p).to_have_url(re.compile(r"/contact\.html#enterprise-enquiry$"))
        expect(p.locator("#enterprise-enquiry")).to_be_visible();metrics["contact"]=verify(p,theme,w,axe)
        p.screenshot(path=str(out/(key+"-discovery.png")),animations="disabled")
        form=p.locator("#enquiry")
        expect(form).to_have_attribute("method","dialog");require(form.get_attribute("action") is None,"form action")
        p.locator("#type").select_option(label="Enterprise discovery")
        require("Enterprise and supplier development" in p.locator("#type option").all_text_contents(),"supplier programme route")
        require("Outplacement or education partnership" in p.locator("#type option").all_text_contents(),"education route")
        p.locator("#name").fill(SENTINEL);p.locator("#email").fill("qualification@example.invalid");p.locator("#organisation").fill(SENTINEL)
        p.locator("#message").fill(SENTINEL+" representative sample workflow")
        form.locator('button[type="submit"]').click()
        expect(p.locator("#form-status")).to_contain_text("pass the local form checks")
        private=p.evaluate("()=>JSON.stringify({local:Object.entries(localStorage),session:Object.entries(sessionStorage),events:window.TURBINE_Telemetry?.inspect()})")
        require(SENTINEL not in private and "qualification@example.invalid" not in private,"sample data persisted")
        checks.append("non-sending enterprise enquiry")
        load(p,origin,"getting-started.html#enterprise-adoption")
        expect(p.locator("#enterprise-adoption")).to_be_visible()
        p.locator('#enterprise-adoption a[href="enterprise.html#enterprise-discovery"]').click()
        expect(p).to_have_url(re.compile(r"/enterprise\.html#enterprise-discovery$"));enterprise(p);checks.append("scoped adoption")
        load(p,origin,"founding-500.html")
        require(p.locator("#f500-tier option").evaluate_all("els=>els.map(e=>e.value)")==["499","599","999","2499"],"founding calculator tier scope")
        require(p.locator("#f500-registration-fields").evaluate("e=>e.matches(':disabled')"),"registration activation")
        checks.append("Founding 500 protected")
        require(not any(r["method"] not in ("GET","HEAD") or SENTINEL in r["url"] or SENTINEL in r["body"] or "qualification@example.invalid" in r["url"] or "qualification@example.invalid" in r["body"] for r in requests),"unexpected request or sample transmission")
    except Exception as e:issues.append(str(e))
    finally:
        issues+=errors+blocked+bad+font;c.close()
    # Independent no-JavaScript navigation from a nested page. No live form exercise.
    c,errors,blocked,bad,font=qa.make_context(browser,origin,w,h,"dark",js=False);p=c.new_page()
    try:
        load(p,origin,"roles/plumber.html")
        link=p.locator('.r5-nojs-nav a[href="../enterprise.html"]');expect(link).to_be_visible();link.click()
        expect(p).to_have_url(re.compile(r"/enterprise\.html$"));enterprise(p)
        expect(p.locator('main a[href="pricing.html#enterprise-plan"]').first).to_be_visible()
        checks.append("native no-JS route")
    except Exception as e:issues.append("no-JS "+str(e))
    finally:issues+=errors+blocked+bad+font;c.close()
    return {"profile":profile,"theme":theme,"checks":checks,"metrics":metrics,"issues":issues,"pass":not issues and len(checks)==7}
def main():
    a=argparse.ArgumentParser();a.add_argument("--engine",choices=("chromium","firefox","webkit"),required=True);a.add_argument("--output",type=Path,required=True);a.add_argument("--axe",type=Path,required=True);args=a.parse_args()
    out=args.output.resolve();require(out!=ROOT and ROOT not in out.parents,"external evidence");out.mkdir(parents=True,exist_ok=True)
    profiles=list(PROFILES) if args.engine=="chromium" else ["desktop","mobile"];rows=[]
    handler=functools.partial(qa.Handler,directory=str(ROOT))
    with http.server.ThreadingHTTPServer(("127.0.0.1",0),handler) as server:
        threading.Thread(target=server.serve_forever,daemon=True).start();origin="http://127.0.0.1:"+str(server.server_port)
        try:
            with sync_playwright() as pw:
                browser=getattr(pw,args.engine).launch(headless=True)
                for profile in profiles:
                    for theme in ("dark","light"):
                        r=run_case(browser,origin,profile,theme,out,args.axe);rows.append(r);print("R46_ENTERPRISE_CASE "+json.dumps(r),flush=True)
                browser.close()
        finally:server.shutdown()
    report={"engine":args.engine,"source":subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT,text=True).strip(),"expected":len(profiles)*2,"passed":sum(r["pass"] for r in rows),"checksPassed":sum(len(r["checks"]) for r in rows),"rows":rows}
    (out/"enterprise.json").write_text(json.dumps(report,indent=2)+"\n");print("R46_ENTERPRISE_RESULT "+json.dumps({k:v for k,v in report.items() if k!="rows"}),flush=True)
    if report["passed"]!=report["expected"]:raise SystemExit(1)
if __name__=="__main__":main()

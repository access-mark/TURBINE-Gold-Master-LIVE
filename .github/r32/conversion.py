"""R32 conversion paths: explicit capacity context, no registration or telemetry activation."""
import argparse,functools,http.server,importlib.util,json,re,subprocess,threading
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
ROOT=Path(__file__).resolve().parents[2]
spec=importlib.util.spec_from_file_location("qa",ROOT/".github/r24/experience_qualification.py")
qa=importlib.util.module_from_spec(spec);spec.loader.exec_module(qa)
PLANS={"499":"sole-proprietor-plan","599":"startup-plan","999":"small-business-plan","2499":"growing-business-plan"}
def main():
    a=argparse.ArgumentParser();a.add_argument("--width",type=int,required=True);a.add_argument("--height",type=int,required=True);a.add_argument("--output",type=Path,required=True);args=a.parse_args()
    out=args.output.resolve();assert ROOT!=out and ROOT not in out.parents;out.mkdir(parents=True,exist_ok=True)
    rows=[]
    with http.server.ThreadingHTTPServer(("127.0.0.1",0),functools.partial(qa.Handler,directory=str(ROOT))) as server:
        threading.Thread(target=server.serve_forever,daemon=True).start();origin="http://127.0.0.1:"+str(server.server_port)
        try:
            with sync_playwright() as pw:
                browser=pw.chromium.launch()
                for theme in ("dark","light"):
                    c,errors,blocked,bad,font=qa.make_context(browser,origin,args.width,args.height,theme)
                    p=c.new_page()
                    def case(name,fn):
                        issues=[];n=0
                        try:n=fn()
                        except Exception as e:
                            issues.append(str(e));p.screenshot(path=str(out/(theme+"-"+name+"-failure.png")),animations="disabled")
                        row={"theme":theme,"case":name,"assertions":n,"issues":issues,"pass":not issues};rows.append(row);print("R32_CASE "+json.dumps(row),flush=True)
                    def plan(amount,id):
                        assert qa.ready(p,origin,"pricing.html")
                        a=p.locator("#"+id+" a[href^='founding-500.html?tier=']")
                        expect(a).to_have_count(1);expect(a).to_have_attribute("href","founding-500.html?tier="+amount+"#f500-offer")
                        a.click();expect(p).to_have_url(re.compile(r"founding-500\.html\?tier="+amount+r"#f500-offer$"))
                        expect(p.locator("#f500-tier")).to_have_value(amount)
                        expect(p.locator("#f500-price")).to_have_text("R"+format(int(amount)*.7,",.2f"))
                        expect(p.locator("#f500-standard-link")).to_have_attribute("href","pricing.html#"+id)
                        assert p.locator("#f500-registration-fields").evaluate("e=>e.disabled && e.matches(':disabled')")
                        assert p.locator("#f500-registration-form").evaluate("e=>Array.from(new FormData(e)).length===0")
                        p.locator("#f500-standard-link").click();expect(p).to_have_url(re.compile("pricing.html#"+id+"$"))
                        return 9
                    for amount,id in PLANS.items():case("tier-"+amount,lambda amount=amount,id=id:plan(amount,id))
                    def hostile():
                        n=0
                        for q in ("tier=1","tier=__proto__","tier=499&tier=2499","tier=0499","tier=499%20","tier=https%3A%2F%2Fexample.invalid"):
                            assert qa.ready(p,origin,"founding-500.html?"+q+"#f500-offer")
                            expect(p.locator("#f500-tier")).to_have_value("999");expect(p.locator("#f500-standard-link")).to_have_attribute("href","pricing.html#small-business-plan");n+=2
                        p.locator("#f500-tier").select_option("599");expect(p.locator("#f500-standard-link")).to_have_attribute("href","pricing.html#startup-plan");n+=1
                        assert p.evaluate("()=>TURBINE_Telemetry.connectWithConsent()===false");return n+1
                    case("hostile-and-manual-selection",hostile)
                    rows.append({"theme":theme,"case":"network-and-browser","issues":errors+blocked+bad+font,"pass":not(errors or blocked or bad or font)})
                    c.close()
                    c,errors,blocked,bad,font=qa.make_context(browser,origin,args.width,args.height,theme,js=False)
                    p=c.new_page();p.goto(origin+"/founding-500.html?tier=499#f500-offer",wait_until="load")
                    expect(p.locator("#f500-tier")).to_have_value("999");expect(p.locator("#f500-standard-link")).to_have_attribute("href","pricing.html");expect(p.locator("#f500-reg-submit")).to_be_disabled()
                    rows.append({"theme":theme,"case":"no-js-safe-default","assertions":3,"issues":errors+blocked+bad+font,"pass":not(errors or blocked or bad or font)});c.close()
                browser.close()
        finally:server.shutdown()
    result={"source":subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT,text=True).strip(),"viewport":[args.width,args.height],"expected":14,"passed":sum(x["pass"] for x in rows),"rows":rows}
    (out/"conversion.json").write_text(json.dumps(result,indent=2)+"\n");print("R32_RESULT "+json.dumps({k:v for k,v in result.items() if k!="rows"}),flush=True)
    if len(rows)!=14 or result["passed"]!=14:raise SystemExit(1)
if __name__=="__main__":main()

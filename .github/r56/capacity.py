"""R50: preserve the fixed commercial catalogue and remove customer-built capacity."""
import argparse, functools, http.server, json, threading
from pathlib import Path
from playwright.sync_api import sync_playwright, expect

ROOT=Path(__file__).resolve().parents[2]
PLANS=[("sole-proprietor","Sole Proprietor","R499"),("startup","Startup","R599"),("small-business","Small Business","R999"),("growing-business","Growing Business","R2,499"),("enterprise","Large Enterprise","R4,999")]
PACKS=[["Storage Mini","R199",["+25 GB files / +2.5 GB database"]],["Storage Standard","R699",["+100 GB files / +10 GB database"]],["Storage Large","R2,499",["+400 GB files / +40 GB database"]],["Compute Mini","R299",["+10 named users / +2 concurrent users","+25 vCPU-hours / +100 GiB-hours per month"]],["Compute Standard","R999",["+50 named users / +10 concurrent users","+100 vCPU-hours / +400 GiB-hours per month"]],["Compute Large","R3,499",["+200 named users / +40 concurrent users","+400 vCPU-hours / +1,600 GiB-hours per month"]],["Scale Mini","R449",["+10 named users / +2 concurrent users","+25 GB files / +2.5 GB database","+25 vCPU-hours / +100 GiB-hours per month"]],["Scale Standard","R1,499",["+50 named users / +10 concurrent users","+100 GB files / +10 GB database","+100 vCPU-hours / +400 GiB-hours per month"]],["Scale Large","R4,999",["+200 named users / +40 concurrent users","+400 GB files / +40 GB database","+400 vCPU-hours / +1,600 GiB-hours per month"]]]

class Handler(http.server.SimpleHTTPRequestHandler):
    def log_message(self,*args):pass
def require(ok,msg):
    if not ok:raise AssertionError(msg)
def static_guard():
    require(not (ROOT/"capacity-pricing.js").exists(),"removed configurator script still present")
    for path in ROOT.rglob("*.html"):
        if ".git" in path.parts:continue
        html=path.read_text(encoding="utf-8").lower()
        for token in ("capacity-estimator","capacity-pricing.js","build the subscription that fits you","data-capacity-pack","capacity-to-savings"):
            require(token not in html,str(path.relative_to(ROOT))+": stale configurator reference "+token)
def run(browser,origin,w,h,theme,out):
    c=browser.new_context(viewport={"width":w,"height":h},device_scale_factor=1,reduced_motion="reduce",service_workers="block")
    unexpected=[];errors=[]
    def route(r):
        from urllib.parse import urlsplit
        u=urlsplit(r.request.url)
        if r.request.method in ("GET","HEAD") and (r.request.url.startswith(origin+"/") or (u.scheme=="https" and u.hostname in ("fonts.googleapis.com","fonts.gstatic.com"))):r.continue_()
        else:unexpected.append((r.request.method,u.hostname,u.path));r.abort()
    c.route("**/*",route)
    c.add_init_script("try{localStorage.setItem('turbine-theme',"+json.dumps(theme)+")}catch(e){}")
    p=c.new_page();p.on("pageerror",lambda e:errors.append(str(e)));p.set_default_timeout(15000)
    def load(path):
        r=p.goto(origin+"/"+path,wait_until="domcontentloaded",timeout=30000)
        require(r and r.status==200,"navigation: "+path)
    try:
        load("pricing.html")
        expect(p.locator(".price-segment-grid > .price-plan")).to_have_count(5)
        for slug,name,price in PLANS:
            card=p.locator("#"+slug+"-plan")
            expect(card.locator("h2")).to_have_text(name)
            expect(card.locator(".price-figure strong")).to_have_text(price)
            expect(card.locator(".price-figure span")).to_be_visible()
            expect(card.locator(".price-figure span")).to_have_text("/ business / month · excl. VAT")
            expect(card.locator(".value-checks li")).to_have_count(3)
        section=p.locator("#capacity-packs")
        expect(section.locator(".three > article")).to_have_count(3)
        options=section.locator(".capacity-pack-option")
        expect(options).to_have_count(9)
        for option,(name,amount,allowances) in zip(options.all(),PACKS):
            expect(option.locator("h4")).to_have_text(name)
            expect(option.locator(".capacity-pack-price strong")).to_be_visible()
            expect(option.locator(".capacity-pack-price strong")).to_have_text(amount)
            expect(option.locator(".capacity-pack-price span")).to_be_visible()
            expect(option.locator(".capacity-pack-price span")).to_have_text("/ month · excl. VAT")
            expect(option.locator(".value-checks li")).to_have_text(allowances)
        expect(p.locator("#savings .savings-fields .value-note").first).to_contain_text("Enter all amounts excluding VAT")
        expect(p.locator("#savings .savings-result .eyebrow")).to_have_text("ILLUSTRATIVE COST COMPARISON · EXCL. VAT")
        expect(section.locator("input,select,textarea,button,form")).to_have_count(0)
        expect(section).to_contain_text("Mini, Standard and Large")
        expect(section).to_contain_text("Requirements beyond the largest qualified profile must remain unavailable")
        expect(section).to_contain_text("One active pack per subscription")
        expect(section).to_contain_text("packs are not stacked")
        expect(section).to_contain_text("Customers approve paid changes")
        expect(p.locator("#capacity-estimator,[data-capacity-estimator],[data-capacity-pack],script[src='capacity-pricing.js']")).to_have_count(0)
        require(p.evaluate("()=>document.documentElement.scrollWidth<=innerWidth+1"),"horizontal overflow")
        if w in (1920,390):
            section.screenshot(path=str(out/f"packs-{w}-{theme}.png"),animations="disabled",timeout=20000)
        # Preserve the existing software-cost comparison, not a capacity purchasing tool.
        p.locator("#enterprise-plan [data-price-amount]").click()
        expect(p.locator("#cost-turbine")).to_have_value("4999")
        p.locator("#savings-reset").click()
        expect(p.locator("#cost-turbine")).to_have_value("499")
        for path in ("enterprise.html","faq.html","getting-started.html","contact.html","command.html","guide.html","my-business.html","founding-500.html"):
            load(path)
            require(p.locator('main a[href="pricing.html#capacity-packs"]').count()>=1,"missing fixed catalogue link: "+path)
            require(p.locator("main").inner_text().count("Large")>=1,"missing Large profile narrative: "+path)
            require(p.locator("main").inner_text().count("Mini")>=1,"missing Mini profile narrative: "+path)
            require(p.locator("main").inner_text().count("Standard")>=1,"missing Standard profile narrative: "+path)
        load("founding-500.html")
        require(p.locator("#f500-tier option").evaluate_all("els=>els.map(e=>e.value)")==["499","599","999","2499","4999"],"five founding preview bands required")
        expect(p.locator('#f500-tier option[value="4999"]')).to_have_text("Large Enterprise · R4,999")
        for tier,anchor in [(499,"sole-proprietor-plan"),(599,"startup-plan"),(999,"small-business-plan"),(2499,"growing-business-plan"),(4999,"enterprise-plan")]:
            p.locator("#f500-tier").select_option(str(tier))
            for index,discount in enumerate((30,25,20,15,10),1):
                p.locator("#f500-wave").select_option(f"{index:02d}")
                cents=tier*(100-discount)
                for field,value in (("price",cents),("standard",tier*100),("year",cents*12),("saving",(tier*100-cents)*12)):
                    expect(p.locator("#f500-"+field)).to_have_text("R"+format(value/100,",.2f"))
                expect(p.locator("#f500-standard-link")).to_have_attribute("href","pricing.html#"+anchor)
        load("founding-500.html?tier=4999#f500-offer")
        expect(p.locator("#f500-tier")).to_have_value("4999")
        expect(p.locator("#f500-price")).to_have_text("R3,499.30")
        expect(p.locator("#f500-year")).to_have_text("R41,991.60")
        expect(p.locator("#f500-saving")).to_have_text("R17,996.40")
        expect(p.locator("#f500-standard-link")).to_have_attribute("href","pricing.html#enterprise-plan")
        if w==1920 and theme=="dark":
            for query in ("tier=5000","tier=4999&tier=599","tier=__proto__"):
                load("founding-500.html?"+query)
                expect(p.locator("#f500-tier")).to_have_value("999")
                expect(p.locator("#f500-price")).to_have_text("R699.30")
            load("founding-500.html?tier=4999#f500-offer")
        if w in (1920,390):
            p.locator("#f500-offer").screenshot(path=str(out/f"founding-enterprise-{w}-{theme}.png"),animations="disabled",timeout=20000)
        form=p.locator("#f500-registration-form")
        fields=form.locator("#f500-registration-fields")
        expect(fields).to_have_attribute("disabled","")
        require(fields.evaluate("e=>e instanceof HTMLFieldSetElement && e.disabled && e.matches(':disabled')"),"native fieldset not disabled")
        controls=form.locator("input,select,textarea,button")
        require(set(controls.evaluate_all("els=>els.map(e=>e.id)"))=={"f500-reg-name","f500-reg-email","f500-reg-business","f500-reg-stage","f500-reg-consent","f500-reg-submit"} and controls.count()==6,"registration inventory changed")
        for control in controls.all():
            expect(control).to_be_disabled()
            require(control.evaluate("e=>e.matches(':disabled')"),"registration control enabled")
        require(form.evaluate("e=>Array.from(new FormData(e).entries()).length===0"),"registration data submittable")
        require(not unexpected and not errors,"unexpected requests/errors "+str((unexpected,errors)))
        return {"viewport":[w,h],"theme":theme,"pass":True}
    finally:c.close()
def main():
    a=argparse.ArgumentParser();a.add_argument("--engine",choices=("chromium","firefox","webkit"),required=True);a.add_argument("--output",type=Path,required=True);args=a.parse_args()
    static_guard()
    out=args.output.resolve();require(ROOT not in out.parents and out!=ROOT,"external evidence required");out.mkdir(parents=True,exist_ok=True)
    rows=[]
    with http.server.ThreadingHTTPServer(("127.0.0.1",0),functools.partial(Handler,directory=str(ROOT))) as server:
        threading.Thread(target=server.serve_forever,daemon=True).start()
        origin="http://127.0.0.1:"+str(server.server_port)
        try:
            with sync_playwright() as pw:
                browser=getattr(pw,args.engine).launch(headless=True)
                for w,h in [(1920,1080),(768,1024),(390,844),(320,900)]:
                    for theme in ["dark","light"]:
                        try:row=run(browser,origin,w,h,theme,out)
                        except Exception as e:row={"viewport":[w,h],"theme":theme,"pass":False,"error":str(e)}
                        rows.append(row);print("R56_CASE "+json.dumps(row),flush=True);(out/"result.json").write_text(json.dumps(rows,indent=2))
                browser.close()
        finally:server.shutdown()
    require(len(rows)==8 and all(r["pass"] for r in rows),"fixed capacity catalogue qualification failed")
if __name__=="__main__":main()

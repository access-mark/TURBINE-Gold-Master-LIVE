"""R49: local commercial calculator arithmetic, boundaries and responsive checks."""
import argparse, functools, http.server, json, threading
from pathlib import Path
from playwright.sync_api import sync_playwright, expect

ROOT=Path(__file__).resolve().parents[2]
PLANS={"sole-proprietor":[499,5,2,10,2,20,80],"startup":[599,10,5,25,5,40,160],"small-business":[999,25,10,50,10,75,300],"growing-business":[2499,50,20,100,15,150,600],"enterprise":[4999,100,25,250,25,250,1000]}
PACKS={"storage-mini":[199,0,0,25,2.5,0,0],"storage-standard":[699,0,0,100,10,0,0],"compute-mini":[299,10,2,0,0,25,100],"compute-standard":[999,50,10,0,0,100,400],"scale-mini":[449,10,2,25,2.5,25,100],"scale-standard":[1499,50,10,100,10,100,400]}
KEYS=["price","users","concurrent","file","db","cpu","memory"]
class Handler(http.server.SimpleHTTPRequestHandler):
    def log_message(self,*args):pass
def require(ok,msg):
    if not ok:raise AssertionError(msg)
def check(page,plan,packs):
    page.locator("#capacity-plan").select_option(plan)
    for key in PACKS:page.locator("#capacity-"+key).fill(str(packs.get(key,0)))
    result=[v+sum(n*PACKS[k][i] for k,n in packs.items()) for i,v in enumerate(PLANS[plan])]
    expected=page.evaluate("n=>new Intl.NumberFormat('en-ZA',{style:'currency',currency:'ZAR'}).format(n)",result[0])
    expect(page.locator("#capacity-total")).to_have_text(expected)
    for value in [f"{result[1]} named users / {result[2]} concurrent users",f"{result[3]} GB files / {result[4]} GB database",f"{result[5]} vCPU-hours / {result[6]} GiB-hours per month"]:
        expect(page.locator("#capacity-allowances")).to_contain_text(value)
    return result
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
        expect(p.locator("[data-capacity-plan]")).to_have_count(5)
        expect(p.locator("[data-capacity-pack]")).to_have_count(6)
        for key,row in PLANS.items():
            expect(p.locator('[data-capacity-plan="'+key+'"] .price-figure strong')).to_have_text("R"+format(row[0],","))
            require(p.locator('[data-capacity-plan="'+key+'"]').evaluate("(e,keys)=>keys.map(k=>Number(e.dataset['capacity'+k[0].toUpperCase()+k.slice(1)]))",KEYS)==row,"plan catalogue mismatch")
            check(p,key,{})
        for key,row in PACKS.items():
            require(p.locator("#capacity-"+key).evaluate("(e,keys)=>keys.map(k=>Number(e.dataset['capacity'+k[0].toUpperCase()+k.slice(1)]))",KEYS)==row,"pack catalogue mismatch")
            check(p,"startup",{key:1})
        check(p,"startup",{"storage-mini":1})
        expect(p.locator("#capacity-advice")).to_contain_text("No compulsory tier upgrade")
        check(p,"startup",{"scale-mini":1})
        expect(p.locator("#capacity-advice")).to_contain_text("Small Business alone")
        check(p,"enterprise",{"scale-standard":2,"storage-mini":3,"compute-standard":1})
        p.locator("#capacity-to-savings").click()
        expect(p.locator("#cost-turbine")).to_have_value("9593")
        p.locator("#capacity-storage-mini").fill("100")
        expect(p.locator("#capacity-total")).to_have_text("Enter valid quantities")
        expect(p.locator("#capacity-to-savings")).to_be_disabled()
        p.locator("#capacity-reset").click()
        check(p,"enterprise",{})
        require(p.evaluate("()=>document.documentElement.scrollWidth<=innerWidth+1"),"pricing horizontal overflow")
        p.locator("#capacity-estimator").screenshot(path=str(out/f"estimator-{w}-{theme}.png"),animations="disabled",timeout=20000)
        load("enterprise.html")
        expect(p.locator("main")).to_contain_text("R4,999")
        expect(p.locator('#enterprise-discovery a[href="pricing.html#capacity-estimator"]')).to_be_visible()
        load("founding-500.html")
        require(p.locator("#f500-tier option").evaluate_all("els=>els.map(e=>e.value)")==["499","599","999","2499"],"founding cohort scope changed")
        # Playwright's ARIA-level disabled assertion is not defined for a fieldset/group.
        # Preserve the stronger accepted native HTML guard and check every actual control.
        form=p.locator("#f500-registration-form")
        fields=form.locator("#f500-registration-fields")
        expect(fields).to_have_count(1)
        expect(fields).to_have_attribute("disabled","")
        require(fields.evaluate("e=>e instanceof HTMLFieldSetElement && e.disabled && e.matches(':disabled')"),"native registration fieldset is not disabled")
        controls=form.locator("input,select,textarea,button")
        expected={"f500-reg-name","f500-reg-email","f500-reg-business","f500-reg-stage","f500-reg-consent","f500-reg-submit"}
        actual=controls.evaluate_all("els=>els.map(e=>e.id)")
        require(len(actual)==len(expected) and set(actual)==expected,"unexpected registration control inventory")
        for control in controls.all():
            expect(control).to_be_disabled()
            require(control.evaluate("e=>e.matches(':disabled')"),"native registration control not disabled")
        require(form.evaluate("e=>Array.from(new FormData(e).entries()).length===0"),"closed registration contains submittable data")
        expect(p.locator("#f500-registration-status")).to_contain_text("Nothing can be submitted or stored")
        require(not unexpected and not errors,"unexpected requests/errors "+str((unexpected,errors)))
        return {"viewport":[w,h],"theme":theme,"pass":True}
    finally:c.close()
def main():
    a=argparse.ArgumentParser();a.add_argument("--engine",choices=("chromium","firefox","webkit"),required=True);a.add_argument("--output",type=Path,required=True);args=a.parse_args()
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
                        rows.append(row);print("R49_CASE "+json.dumps(row),flush=True);(out/"result.json").write_text(json.dumps(rows,indent=2))
                browser.close()
        finally:server.shutdown()
    require(len(rows)==8 and all(r["pass"] for r in rows),"commercial preview qualification failed")
if __name__=="__main__":main()

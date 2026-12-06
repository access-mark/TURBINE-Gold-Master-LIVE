"""R52: current no-touch enterprise journeys and isolated partnership preview."""
import argparse,functools,http.server,importlib.util,json,re,subprocess,threading
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
ROOT=Path(__file__).resolve().parents[2]
spec=importlib.util.spec_from_file_location("qa",ROOT/".github/r46/experience_qualification.py")
qa=importlib.util.module_from_spec(spec);spec.loader.exec_module(qa)
PROFILES={"desktop":(1920,1080),"tablet":(768,1024),"mobile":(390,844),"reflow":(320,900)}
SENTINEL="R52_SYNTHETIC_ONLY"
def require(ok,msg):
    if not ok:raise AssertionError(msg)
def load(p,origin,path):
    require(qa.ready(p,origin,path),"unstable layout "+path)
def verify(p,theme,w,axe):
    # A successful URL assertion only proves navigation committed. Unlike qa.ready,
    # a clicked destination has not necessarily finished loading its deferred
    # scripts or web fonts. Qualify the actual destination without reloading it.
    p.wait_for_load_state("load",timeout=30000)
    p.wait_for_function("""expected=>(document.documentElement.dataset.theme||'dark')===expected""",arg=theme,timeout=15000)
    stable=p.evaluate("""async()=>{
      for(const i of document.images)i.loading='eager';
      await Promise.all(Array.from(document.images).map(i=>i.decode().catch(()=>{})));
      await document.fonts.ready;
      const key=()=>JSON.stringify([document.documentElement.scrollWidth,document.documentElement.scrollHeight,...Array.from(document.querySelectorAll('.header,.head-inner,main,.trial-launch')).map(e=>{const r=e.getBoundingClientRect();return [r.x,r.y,r.width,r.height]})]);
      let last='',same=0;
      for(let i=0;i<30;i++){await new Promise(r=>setTimeout(r,70));const now=key();if(now===last)same++;else same=0;last=now;if(same>=3)return true;}
      return false;
    }""")
    require(stable,"unstable clicked destination "+p.url)
    metrics=p.evaluate(qa.METRICS)
    require(metrics["theme"]==theme,"theme on "+p.url)
    require(metrics["documentSize"][0]<=w+1,"horizontal overflow")
    require(not metrics["brokenVisibleImages"],"broken image")
    require(metrics["loadedDMFaces"]>0,"font not loaded on "+p.url)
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
def partner_artwork(section):
    img=section.locator('img[src="assets/turbine-r63-partner-1672.webp"]')
    expect(img).to_have_count(1)
    img.scroll_into_view_if_needed()
    img.evaluate("async img=>{await img.decode()}")
    expect(img).to_be_visible()
    geometry=img.evaluate("""img=>{
      const r=img.getBoundingClientRect(),parent=img.closest('.split').getBoundingClientRect();
      return {width:r.width,height:r.height,naturalWidth:img.naturalWidth,naturalHeight:img.naturalHeight,contained:r.left>=parent.left-1&&r.right<=parent.right+1,alt:img.alt,link:img.parentElement.getAttribute('href')};
    }""")
    require(geometry["naturalWidth"]==1672 and geometry["naturalHeight"]==941 and geometry["width"]>0 and geometry["contained"] and abs(geometry["width"]/geometry["height"]-1672/941)<.06,"approved artwork geometry "+json.dumps(geometry))
    require("customers, suppliers and dealers" in geometry["alt"] and "own data and authority" in geometry["alt"] and geometry["link"]=="assets/turbine-r63-partner-1672.webp","accessible full-size artwork "+json.dumps(geometry))
    return geometry


# Diagnostic only: compare original native clicks against stable and hit-tested native clicks.
# No retry, forced click, redirected navigation or product changes.
DIAG_MODE="observed_immediate"
def diagnostic_click(p,target,label,metrics):
    evidence=metrics.setdefault("navigationProbe",[])
    def snapshot():
        return target.evaluate("""e=>{
          const r=e.getBoundingClientRect(), x=r.x+r.width/2,y=r.y+r.height/2;
          const h=document.elementFromPoint(x,y);
          return {href:e.getAttribute('href'),url:location.href,ready:document.readyState,fonts:document.fonts.status,scrollY:scrollY,viewport:[innerWidth,innerHeight],rect:[r.x,r.y,r.width,r.height],centerHit:h===e||e.contains(h),hit:h?{tag:h.tagName,id:h.id,cls:String(h.className)}:null,pendingImages:[...document.images].filter(i=>!i.complete).map(i=>i.getAttribute('src'))};
        }""")
    record={"label":label,"mode":DIAG_MODE,"before":snapshot(),"navigationRequests":[]}
    evidence.append(record)
    def observe(req):
        if req.is_navigation_request():record["navigationRequests"].append({"url":req.url,"method":req.method})
    p.on("request",observe)
    if DIAG_MODE=="settled":
        p.wait_for_load_state("load",timeout=30000)
        p.evaluate("async()=>{await document.fonts.ready}")
        target.evaluate("e=>e.scrollIntoView({block:'center',inline:'nearest',behavior:'instant'})")
        last=None;stable=0
        for _ in range(30):
            now=snapshot()
            if last==now["rect"] and now["centerHit"]:stable+=1
            else:stable=0
            last=now["rect"]
            if stable>=3:break
            p.wait_for_timeout(70)
        record["settled"]=snapshot()
        require(stable>=3 and record["settled"]["centerHit"],"navigation target not stable/hittable "+json.dumps(record))
    target.click(timeout=10000)
    record["afterClickUrl"]=p.url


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
        expect(p.locator("#enterprise-plan .price-figure strong")).to_have_text("R4,999")
        expect(p.locator("#enterprise-plan .price-figure span")).to_have_text("/ business / month · excl. VAT")
        require(p.locator("[data-price-amount]").evaluate_all("els=>els.map(e=>e.dataset.priceAmount)")==["499","599","999","2499","4999"],"five standard prices")
        require(p.locator("#capacity-estimator,[data-capacity-pack]").count()==0,"customer-built capacity restored")
        metrics["pricing"]=verify(p,theme,w,axe)
        p.locator("#enterprise-plan").scroll_into_view_if_needed();p.screenshot(path=str(out/(key+"-pricing.png")),animations="disabled")
        p.locator("#enterprise-plan [data-price-amount]").click()
        expect(p.locator("#cost-turbine")).to_have_value("4999")
        checks.append("enterprise savings comparison")
        p.locator('#enterprise-plan a[href="enterprise.html"]').click()
        expect(p).to_have_url(re.compile(r"/enterprise\.html$"));enterprise(p)
        diagnostic_click(p,p.locator('#enterprise-discovery a[href="pricing.html#capacity-packs"]'),"enterprise_to_capacity",metrics)
        expect(p).to_have_url(re.compile(r"/pricing\.html#capacity-packs$"))
        section=p.locator("#capacity-packs")
        expect(section.locator(".capacity-pack-option h4")).to_have_text(["Storage Mini","Storage Standard","Storage Large","Compute Mini","Compute Standard","Compute Large","Scale Mini","Scale Standard","Scale Large"])
        expect(section.locator(".capacity-pack-price strong")).to_have_text(["R199","R699","R2,499","R299","R999","R3,499","R449","R1,499","R4,999"])
        expect(section.locator(".capacity-pack-price span")).to_have_text(["/ month · excl. VAT","/ month · excl. VAT","/ month · excl. VAT","/ month · excl. VAT","/ month · excl. VAT","/ month · excl. VAT","/ month · excl. VAT","/ month · excl. VAT","/ month · excl. VAT"])
        expect(section).to_contain_text("One active pack per subscription")
        for option,allowances in zip(section.locator(".capacity-pack-option").all(),[["+25 GB files / +2.5 GB database"],["+100 GB files / +10 GB database"],["+400 GB files / +40 GB database"],["+10 named users / +2 concurrent users","+25 vCPU-hours / +100 GiB-hours per month"],["+50 named users / +10 concurrent users","+100 vCPU-hours / +400 GiB-hours per month"],["+200 named users / +40 concurrent users","+400 vCPU-hours / +1,600 GiB-hours per month"],["+10 named users / +2 concurrent users","+25 GB files / +2.5 GB database","+25 vCPU-hours / +100 GiB-hours per month"],["+50 named users / +10 concurrent users","+100 GB files / +10 GB database","+100 vCPU-hours / +400 GiB-hours per month"],["+200 named users / +40 concurrent users","+400 GB files / +40 GB database","+400 vCPU-hours / +1,600 GiB-hours per month"]]):
            expect(option.locator(".value-checks li")).to_have_text(allowances)
        expect(section.locator("input,select,textarea,form,button")).to_have_count(0)
        checks.append("fixed self-service capacity route")
        p.locator('#enterprise-plan a[href="enterprise.html"]').click()
        expect(p).to_have_url(re.compile(r"/enterprise\.html$"));enterprise(p)
        p.locator('#enterprise-ecosystem a[href="contact.html#enterprise-enquiry"]').click()
        expect(p).to_have_url(re.compile(r"/contact\.html#enterprise-enquiry$"))
        expect(p.locator("#enterprise-enquiry")).to_be_visible();metrics["contact"]=verify(p,theme,w,axe)
        p.screenshot(path=str(out/(key+"-discovery.png")),animations="disabled")
        form=p.locator("#enquiry")
        expect(form).to_have_attribute("method","dialog");require(form.get_attribute("action") is None,"form action")
        p.locator("#type").select_option(label="Enterprise and supplier development")
        require("Enterprise and supplier development" in p.locator("#type option").all_text_contents(),"supplier programme route")
        require("Outplacement or education partnership" in p.locator("#type option").all_text_contents(),"education route")
        p.locator("#name").fill(SENTINEL);p.locator("#email").fill("qualification@example.invalid");p.locator("#organisation").fill(SENTINEL)
        p.locator("#message").fill(SENTINEL+" representative sample workflow")
        form.locator('button[type="submit"]').click()
        expect(p.locator("#form-status")).to_contain_text("pass the local form checks")
        private=p.evaluate("()=>JSON.stringify({local:Object.entries(localStorage),session:Object.entries(sessionStorage),events:window.TURBINE_Telemetry?.inspect()})")
        require(SENTINEL not in private and "qualification@example.invalid" not in private,"sample data persisted")
        checks.append("separate non-sending partnership enquiry")
        load(p,origin,"getting-started.html#enterprise-adoption")
        expect(p.locator("#enterprise-adoption")).to_be_visible()
        p.locator('#enterprise-adoption a[href="enterprise.html#enterprise-discovery"]').click()
        expect(p).to_have_url(re.compile(r"/enterprise\.html#enterprise-discovery$"));enterprise(p);checks.append("self-service adoption")
        load(p,origin,"pricing.html#enterprise-plan")
        p.locator('#savings a[href="trial.html#request"]').first.click()
        expect(p).to_have_url(re.compile(r"/trial\.html#request$"))
        metrics["trial"]=verify(p,theme,w,axe)
        trial=p.locator("#enquiry")
        expect(trial).to_have_attribute("method","dialog");require(trial.get_attribute("action") is None,"trial form action")
        p.locator("#name").fill(SENTINEL);p.locator("#email").fill("qualification@example.invalid");p.locator("#organisation").fill(SENTINEL)
        trial.locator('button[type="submit"]').click()
        expect(p.locator("#form-status")).to_contain_text("No information was sent and no account or trial was created.")
        private=p.evaluate("()=>JSON.stringify({local:Object.entries(localStorage),session:Object.entries(sessionStorage),events:window.TURBINE_Telemetry?.inspect()})")
        require(SENTINEL not in private and "qualification@example.invalid" not in private,"sample trial data persisted")
        checks.append("non-activating self-service trial")
        load(p,origin,"founding-500.html")
        require(p.locator("#f500-tier option").evaluate_all("els=>els.map(e=>e.value)")==["499","599","999","2499","4999"],"five founding pricing preview bands")
        require(p.locator("#f500-registration-fields").evaluate("e=>e.matches(':disabled')"),"registration activation")
        controls=p.locator("#f500-registration-form").locator("input,select,textarea,button")
        require(controls.count()==6 and all(control.evaluate("e=>e.matches(':disabled')") for control in controls.all()),"registration control activation")
        p.locator("#f500-tier").select_option("4999")
        p.locator("#f500-wave").select_option("01")
        expect(p.locator("#f500-price")).to_have_text("R3,499.30")
        expect(p.locator("#f500-standard-link")).to_have_attribute("href","pricing.html#enterprise-plan")
        checks.append("Founding 500 protected")
        load(p,origin,"index.html#market-routes")
        routes=p.locator("#market-routes")
        expect(routes.locator("h2")).to_contain_text("Grow the businesses")
        expect(routes.locator("h3")).to_have_text(["Customer loyalty","Distribution","Independent growth"])
        expect(routes.locator('a[href="founding-500.html#f500-registration"]')).to_be_visible()
        expect(routes.locator(".scale-note > div")).to_have_count(3)
        metrics["homepageArtwork"]=partner_artwork(routes)
        geometry=routes.evaluate("""s=>{
          const split=s.querySelector('.split'),cards=s.querySelector('.scale-note'),wrap=s.querySelector('.wrap');
          const r=e=>e.getBoundingClientRect();
          const a=r(split.children[0]),b=r(split.children[1]),c=r(cards),w=r(wrap),g=r(split);
          return {gap:c.top-g.bottom,contained:[...split.children,...cards.children].every(e=>r(e).left>=w.left-1&&r(e).right<=w.right+1),balanced:Math.abs(a.width-b.width)<=2||b.top>=a.bottom+16,svg:r(split.querySelector('img')).width>0};
        }""")
        require(geometry["gap"]>=20 and geometry["contained"] and geometry["balanced"] and geometry["svg"],"homepage partnership geometry "+json.dumps(geometry))
        routes.screenshot(path=str(out/(key+"-homepage-partnership.png")),animations="disabled")
        checks.append("homepage partnership visual geometry")
        routes.locator('a[href="trade-partnerships.html"]').click()
        expect(p).to_have_url(re.compile(r"/trade-partnerships\.html$"))
        expect(p.locator("#how-partnerships-work")).to_be_visible()
        trade=p.locator("#how-partnerships-work")
        expect(trade.locator(".three > article")).to_have_count(3)
        expect(trade.locator("form,input,select,textarea")).to_have_count(0)
        expect(p.locator('#partner-governance')).to_contain_text('does not consume the 500 public Founding 500 places')
        expect(trade).to_contain_text("Sponsors do not acquire access to private tenant records")
        expect(p.locator("#partner-governance")).to_contain_text("No automatic paid conversion")
        trade.scroll_into_view_if_needed()
        p.screenshot(path=str(out/(key+"-trade-partnerships.png")),animations="disabled")
        metrics["partnership"]=verify(p,theme,w,axe)
        geometry=trade.evaluate("""s=>{
          const split=s.querySelector('.split'),follow=s.querySelector('.enterprise-scope-followup'),cards=follow.querySelector('.three'),wrap=s.querySelector('.wrap');
          const r=e=>e.getBoundingClientRect(),w=r(wrap),g=r(split),c=r(cards),d=r(split.querySelector('img'));
          const computed=getComputedStyle(split),f=getComputedStyle(follow);
          return {gap:c.top-g.bottom,expectedGap:parseFloat(f.marginBlockStart),align:computed.alignItems,contained:[...split.children,...cards.children].every(e=>r(e).left>=w.left-1&&r(e).right<=w.right+1),textPanel:split.children[1].classList.contains('tile'),diagram:d.width>0&&d.height>0&&Math.abs(d.width/d.height-1672/941)<.06};
        }""")
        require(geometry["gap"]>=13.5 and geometry["gap"]>=geometry["expectedGap"]-1 and geometry["align"]=="start" and geometry["contained"] and not geometry["textPanel"] and geometry["diagram"],"dedicated partnership geometry "+json.dumps(geometry))
        trade.screenshot(path=str(out/(key+"-partner-spacing.png")),animations="disabled")
        metrics["partnershipArtwork"]=partner_artwork(trade)
        checks.append("dedicated partnership visual spacing")
        expect(p.locator("#partner-economics")).to_contain_text("R598,800")
        expect(p.locator("#partner-outcomes")).to_contain_text("Activation and continued use")
        expect(p.locator("#partner-questions .two > article")).to_have_count(6)
        p.locator("#partner-economics").scroll_into_view_if_needed()
        p.screenshot(path=str(out/(key+"-partnership-economics.png")),animations="disabled")
        checks.append("two independent acquisition channels")
        load(p,origin,"index.html")
        if p.locator("#menu").is_visible():
            p.locator("#menu").click()
            target=p.locator('#mobile-nav a[href="trade-partnerships.html"]')
        else:
            target=p.locator('.nav > a[href="trade-partnerships.html"]')
        expect(target).to_be_visible()
        target.click()
        expect(p).to_have_url(re.compile(r"/trade-partnerships\.html$"))
        checks.append("first-class partnership navigation")
        load(p,origin,"roles/plumber.html")
        p.locator("#website-guide-trigger").click()
        target=p.locator('#website-guide-panel a[href="../trade-partnerships.html"]')
        expect(target).to_be_visible()
        target.scroll_into_view_if_needed()
        target.click()
        expect(p).to_have_url(re.compile(r"/trade-partnerships\.html$"))
        checks.append("nested occupation partnership guide")
        load(p,origin,"pricing.html#trade-pricing")
        p.locator('#trade-pricing a[href="trade-partnerships.html"]').click()
        expect(p).to_have_url(re.compile(r"/trade-partnerships\.html$"))
        expect(p.locator("#how-partnerships-work")).to_be_visible()
        checks.append("pricing sponsorship route")
        load(p,origin,"founding-500.html#f500-faq")
        detail=p.locator("#f500-faq details").filter(has_text="Do corporate sponsorships use Founding 500 places?")
        expect(detail).to_have_count(1)
        detail.locator("summary").click()
        expect(detail).to_contain_text("do not consume the 500 public places")
        detail.locator('a[href="trade-partnerships.html"]').click()
        expect(p).to_have_url(re.compile(r"/trade-partnerships\.html$"))
        checks.append("public founding allocation independent")
        p.locator('.page-hero a[href="contact.html#trade-partnership-enquiry"]').click()
        expect(p).to_have_url(re.compile(r"/contact\.html#trade-partnership-enquiry$"))
        expect(p.locator("#trade-partnership-enquiry")).to_be_visible()
        p.locator('#trade-partnership-enquiry a[href="#request"]').click()
        expect(p).to_have_url(re.compile(r"/contact\.html#request$"))
        form=p.locator("#enquiry")
        expect(form).to_have_attribute("method","dialog")
        require(form.get_attribute("action") is None,"trade form action")
        p.locator("#type").select_option(label="Trade partnership sponsorship")
        p.locator("#name").fill(SENTINEL);p.locator("#email").fill("qualification@example.invalid");p.locator("#organisation").fill(SENTINEL)
        p.locator("#message").fill(SENTINEL+" sponsorship preview")
        form.locator('button[type="submit"]').click()
        expect(p.locator("#form-status")).to_contain_text("pass the local form checks")
        private=p.evaluate("()=>JSON.stringify({local:Object.entries(localStorage),session:Object.entries(sessionStorage),events:window.TURBINE_Telemetry?.inspect()})")
        require(SENTINEL not in private and "qualification@example.invalid" not in private,"trade sample data persisted")
        checks.append("non-sending sponsor enquiry")
        require(not any(r["method"] not in ("GET","HEAD") or SENTINEL in r["url"] or SENTINEL in r["body"] or "qualification@example.invalid" in r["url"] or "qualification@example.invalid" in r["body"] for r in requests),"unexpected request or sample transmission")
    except Exception as e:issues.append(str(e))
    finally:
        issues+=errors+blocked+bad+font;c.close()
    # Independent no-JavaScript navigation from a nested page. No live form exercise.
    c,errors,blocked,bad,font=qa.make_context(browser,origin,w,h,"dark",js=False);p=c.new_page()
    try:
        response=p.goto(origin+"/roles/plumber.html",wait_until="load",timeout=30000)
        require(response and response.status==200,"no-JS navigation")
        link=p.locator('.r5-nojs-nav a[href="../enterprise.html"]');expect(link).to_be_visible();link.click()
        expect(p).to_have_url(re.compile(r"/enterprise\.html$"));enterprise(p)
        link=p.locator('main a[href="pricing.html#enterprise-plan"]').first
        expect(link).to_be_visible();link.click()
        expect(p).to_have_url(re.compile(r"/pricing\.html#enterprise-plan$"))
        expect(p.locator("#enterprise-plan .price-figure strong")).to_have_text("R4,999")
        expect(p.locator("#enterprise-plan .price-figure span")).to_have_text("/ business / month · excl. VAT")
        expect(p.locator("#capacity-packs .capacity-pack-option")).to_have_count(9)
        checks.append("native no-JS route")
        p.locator('#trade-pricing a[href="trade-partnerships.html"]').click()
        expect(p).to_have_url(re.compile(r"/trade-partnerships\.html$"))
        diagnostic_click(p,p.locator('.page-hero a[href="contact.html#trade-partnership-enquiry"]'),"trade_to_contact_no_js",metrics)
        expect(p).to_have_url(re.compile(r"/contact\.html#trade-partnership-enquiry$"))
        expect(p.locator('#trade-partnership-enquiry a[href="#request"]')).to_be_visible()
        checks.append("native no-JS sponsored route")
    except Exception as e:issues.append("no-JS "+str(e))
    finally:issues+=errors+blocked+bad+font;c.close()
    return {"profile":profile,"theme":theme,"checks":checks,"metrics":metrics,"issues":issues,"pass":not issues and len(checks)==19}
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
                        r=run_case(browser,origin,profile,theme,out,args.axe);rows.append(r);print("R57_ENTERPRISE_CASE "+json.dumps(r),flush=True)
                browser.close()
        finally:server.shutdown()
    report={"engine":args.engine,"source":subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT,text=True).strip(),"expected":len(profiles)*2,"passed":sum(r["pass"] for r in rows),"checksPassed":sum(len(r["checks"]) for r in rows),"rows":rows}
    (out/"enterprise.json").write_text(json.dumps(report,indent=2)+"\n");print("R63A_ENTERPRISE_RESULT "+json.dumps({k:v for k,v in report.items() if k!="rows"}),flush=True)
    if report["passed"]!=report["expected"]:raise SystemExit(1)
if __name__=="__main__":main()

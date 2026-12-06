"""R24 bounded current-source browser qualification, with reviewable evidence.
No public-site interaction, live registration, writes to source, or telemetry transmission."""
import argparse
from collections import Counter
import functools
import hashlib
import http.server
import json
from pathlib import Path
import subprocess
import threading
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright, expect

ROOT=Path(__file__).resolve().parents[2]
REPRESENTATIVE={"trade-partnerships.html","enterprise.html","getting-started.html","contact.html","business-types.html","index.html","founding-500.html","pricing.html","occupations.html","my-business.html","trial.html","experience.html","industry-05.html"}
FONT_HOSTS={"fonts.googleapis.com","fonts.gstatic.com"}
TAGS=["wcag2a","wcag2aa","wcag21a","wcag21aa","wcag22a","wcag22aa"]

class Handler(http.server.SimpleHTTPRequestHandler):
    def log_message(self,*args):pass

def make_context(browser,origin,w,h,theme,js=True,font=True):
    c=browser.new_context(viewport={"width":w,"height":h},device_scale_factor=1,reduced_motion="reduce",service_workers="block",locale="en-ZA",timezone_id="Africa/Johannesburg",java_script_enabled=js)
    errors=[];blocked=[];bad_http=[];font_errors=[]
    def route(r):
        u=urlsplit(r.request.url)
        if r.request.method not in ("GET","HEAD"):
            blocked.append({"method":r.request.method,"host":u.hostname,"path":u.path});r.abort();return
        if r.request.url.startswith(origin+"/"):
            r.continue_();return
        if font and u.scheme=="https" and u.hostname in FONT_HOSTS and u.port in (None,443) and not u.username and not u.password:
            r.continue_();return
        blocked.append({"method":r.request.method,"host":u.hostname,"path":u.path});r.abort()
    c.route("**/*",route)
    c.add_init_script("try{if(localStorage.getItem('turbine-theme')===null)localStorage.setItem('turbine-theme',"+json.dumps(theme)+")}catch(e){}")
    def attach(p):
        p.on("pageerror",lambda e:errors.append(str(e)))
        def response(r):
            if r.status>=400:
                if r.url.startswith(origin+"/"):bad_http.append({"status":r.status,"url":r.url})
                elif urlsplit(r.url).hostname in FONT_HOSTS:font_errors.append({"status":r.status,"host":urlsplit(r.url).hostname})
        p.on("response",response)
    c.on("page",attach)
    return c,errors,blocked,bad_http,font_errors

def ready(page,origin,path):
    r=page.goto(origin+"/"+path,wait_until="load",timeout=30000)
    if not r or (r.status!=200 and not(path=="404.html" and r.status==404)):raise RuntimeError("navigation failure "+path)
    return page.evaluate("""async()=>{
      for(const i of document.images)i.loading='eager';
      await Promise.all(Array.from(document.images).map(i=>i.decode().catch(()=>{})));
      await document.fonts.ready;
      const key=()=>JSON.stringify([document.documentElement.scrollWidth,document.documentElement.scrollHeight,...Array.from(document.querySelectorAll('.header,.head-inner,main,.trial-launch')).map(e=>{const r=e.getBoundingClientRect();return [r.x,r.y,r.width,r.height]})]);
      let last='',same=0;
      for(let i=0;i<30;i++){await new Promise(r=>setTimeout(r,70));const now=key();if(now===last)same++;else same=0;last=now;if(same>=3)return true;}
      return false;
    }""")

METRICS="""()=>{
 const shown=e=>{const r=e.getBoundingClientRect(),s=getComputedStyle(e);return r.width>0&&r.height>0&&e.getClientRects().length>0&&s.visibility!=='hidden'&&s.display!=='none'};
 const rect=e=>{const r=e.getBoundingClientRect();return [r.x,r.y,r.width,r.height].map(x=>Math.round(x*100)/100)};
 const text=Array.from(document.querySelectorAll('main *')).filter(e=>shown(e)&&Array.from(e.childNodes).some(n=>n.nodeType===3&&n.textContent.trim()));
 const visibleImages=Array.from(document.images).filter(shown);
 const controls=Array.from(document.querySelectorAll('a[href],button,input,select,textarea,summary')).filter(shown).filter(e=>!e.matches(':disabled'));
 const directText=e=>Array.from(e.childNodes).filter(n=>n.nodeType===3).map(n=>n.textContent.trim()).filter(Boolean).join(' ').slice(0,100);
 const compact=e=>({tag:e.tagName,id:e.id,cls:(e.getAttribute('class')||'').slice(0,160),rect:rect(e)});
 const face=Array.from(document.fonts).filter(f=>f.family.replace(/["']/g,'')==='DM Sans');
 const tiny=text.filter(e=>parseFloat(getComputedStyle(e).fontSize)<12).map(e=>({...compact(e),px:getComputedStyle(e).fontSize,text:directText(e)}));
 const clipped=text.filter(e=>{const s=getComputedStyle(e);return /hidden|clip/.test(s.overflowX)&&e.clientWidth>0&&e.scrollWidth>e.clientWidth+2}).map(compact);
 const spacing=Array.from(document.querySelectorAll('main .tile,main .context-note,main .belief-card,main .f500-panel,main .callout')).filter(shown).slice(0,25).map(e=>{const s=getComputedStyle(e);return {...compact(e),padding:[s.paddingTop,s.paddingRight,s.paddingBottom,s.paddingLeft],font:s.fontSize,lineHeight:s.lineHeight}});
 return {theme:document.documentElement.dataset.theme||'dark',viewport:[innerWidth,innerHeight],documentSize:[document.documentElement.scrollWidth,document.documentElement.scrollHeight],
 bodyFont:getComputedStyle(document.body).fontFamily,loadedDMFaces:face.filter(f=>f.status==='loaded').length,dmFaceCount:face.length,
 brokenVisibleImages:visibleImages.filter(i=>!i.complete||!i.naturalWidth).map(i=>i.getAttribute('src')),
 smallTextCount:tiny.length,smallTextExamples:tiny.slice(0,20),clippedTextCount:clipped.length,clippedTextExamples:clipped.slice(0,12),
 compactTargetsCount:controls.filter(e=>{const r=e.getBoundingClientRect();return r.width<24||r.height<24}).length,
 compactTargetsExamples:controls.filter(e=>{const r=e.getBoundingClientRect();return r.width<24||r.height<24}).slice(0,12).map(compact),
 paddingSamples:spacing,visibleControls:controls.length,visibleImages:visibleImages.length,headings:Array.from(document.querySelectorAll('main h1,main h2,main h3')).filter(shown).slice(0,16).map(e=>({tag:e.tagName,px:getComputedStyle(e).fontSize,lineHeight:getComputedStyle(e).lineHeight,text:e.textContent.trim().slice(0,80)}))};
}"""

def axe_scan(page,axe):
    page.add_script_tag(path=str(axe))
    result=page.evaluate("""async tags=>{const r=await axe.run(document,{runOnly:{type:'tag',values:tags},resultTypes:['violations','incomplete','passes','inapplicable']});return {violations:r.violations.map(x=>({id:x.id,impact:x.impact,help:x.help,helpUrl:x.helpUrl,nodes:x.nodes.map(n=>({target:n.target,summary:n.failureSummary})).slice(0,12),nodeCount:x.nodes.length})),incomplete:r.incomplete.map(x=>({id:x.id,nodeCount:x.nodes.length})),passedRules:r.passes.length}}""",TAGS)
    return result

def render_job(browser,origin,args,out):
    pages=sorted(p.relative_to(ROOT).as_posix() for p in ROOT.rglob("*.html") if not any(s.startswith(".") for s in p.relative_to(ROOT).parts))
    if len(pages)!=100:raise RuntimeError("unexpected page count")
    rows=[];failures=[];manual=[]
    for theme in ("dark","light"):
        for path in pages:
            c,errors,blocked,bad_http,font_errors=make_context(browser,origin,args.width,args.height,theme)
            try:
                page=c.new_page()
                stable=ready(page,origin,path)
                m=page.evaluate(METRICS)
                scan=args.full_axe or path in REPRESENTATIVE
                a=axe_scan(page,args.axe) if scan else None
                png_hash=None
                if path in REPRESENTATIVE:
                    # Preserve actual reviewable PNGs, not just hashes. Only eight page
                    # families per viewport/theme to bound artifact storage.
                    dest=out/(path.replace("/","-").replace(".html","")+"-"+theme+".png")
                    png=page.screenshot(path=str(dest),full_page=True,animations="disabled",timeout=30000)
                    png_hash=hashlib.sha256(png).hexdigest()
                issues=[]
                if not stable:issues.append("layout not stable")
                if m["theme"]!=theme:issues.append("theme mismatch")
                if m["documentSize"][0]>args.width+1:issues.append("horizontal overflow")
                if m["brokenVisibleImages"]:issues.append("broken visible images")
                if not m["loadedDMFaces"]:issues.append("DM Sans not proven loaded")
                if errors or bad_http or font_errors or blocked:issues.append("browser or request errors")
                if a and a["violations"]:issues.append("automated WCAG rule violations")
                row={"page":path,"theme":theme,"viewport":[args.width,args.height],"stable":stable,"metrics":m,"axe":a,"errors":errors,"httpErrors":bad_http,"fontErrors":font_errors,"blockedRequests":blocked,"screenshotSha256":png_hash,"issues":issues}
                rows.append(row)
                if issues:failures.append({"page":path,"theme":theme,"issues":issues})
                if m["smallTextCount"] or m["clippedTextCount"] or m["compactTargetsCount"] or (a and a["incomplete"]):manual.append({"page":path,"theme":theme,"smallText":m["smallTextCount"],"clippedText":m["clippedTextCount"],"compactTargets":m["compactTargetsCount"],"axeIncomplete":len(a["incomplete"]) if a else None})
            except Exception as e:
                failures.append({"page":path,"theme":theme,"error":str(e)})
            finally:c.close()
    report={"source":subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT,text=True).strip(),"viewport":[args.width,args.height],"expected":200,"rendered":len(rows),"axeScans":sum(r["axe"] is not None for r in rows),"screenshots":sum(bool(r["screenshotSha256"]) for r in rows),"fontLoaded":sum(bool(r["metrics"]["loadedDMFaces"]) for r in rows),"failures":failures,"manualReview":manual,"scope":"Current-source visual observations and automated accessibility; no prior-CSS equivalence waiver, no manual WCAG certification"}
    (out/"render-report.json").write_text(json.dumps({"summary":report,"rows":rows},indent=2,ensure_ascii=True)+"\n",encoding="utf-8")
    print("R46_RENDER_RESULT "+json.dumps({**report,"failures":len(failures),"manualReview":len(manual),"failureExamples":failures[:8]}),flush=True)
    return not failures and len(rows)==200

def interaction_job(browser,origin,args,out):
    results=[]
    def case(name,path,fn,js=True):
        c,errors,blocked,bad_http,font_errors=make_context(browser,origin,args.width,args.height,"dark",js=js)
        try:
            page=c.new_page()
            if js:ready(page,origin,path)
            else:page.goto(origin+"/"+path,wait_until="load",timeout=30000)
            count=fn(page,c)
            if errors or blocked or bad_http or font_errors:raise AssertionError(str({"errors":errors,"blocked":blocked,"http":bad_http,"fonts":font_errors}))
            results.append({"case":name,"status":"PASS","assertions":count})
        except Exception as e:
            results.append({"case":name,"status":"FAIL","error":str(e),"pageErrors":errors,"blockedRequests":blocked})
            try:page.screenshot(path=str(out/(name+"-failure.png")),full_page=True,animations="disabled")
            except Exception:pass
        finally:c.close()
    def header(p,c):
        n=0
        theme=p.locator("#theme");theme.click();expect(p.locator("html")).to_have_attribute("data-theme","light");n+=1
        p.reload(wait_until="load");expect(p.locator("html")).to_have_attribute("data-theme","light");n+=1
        theme.click();expect(p.locator("html")).to_have_attribute("data-theme","dark");n+=1
        guide=p.locator("#website-guide-trigger");guide.click();expect(p.locator("#website-guide-panel")).to_be_visible();expect(guide).to_have_attribute("aria-expanded","true");n+=2
        expect(p.locator("#website-guide-close")).to_be_focused();n+=1
        p.keyboard.press("Escape");expect(p.locator("#website-guide-panel")).to_be_hidden();expect(guide).to_be_focused();n+=2
        if p.locator("#menu").is_visible():
            menu=p.locator("#menu");menu.click();expect(menu).to_have_attribute("aria-expanded","true");expect(p.locator("#mobile-nav")).to_be_visible();n+=2
            p.keyboard.press("Escape");expect(menu).to_have_attribute("aria-expanded","false");expect(menu).to_be_focused();n+=2
            menu.click();guide.click();expect(menu).to_have_attribute("aria-expanded","false");expect(p.locator("#website-guide-panel")).to_be_visible();n+=2
        else:
            summary=p.locator(".r5-product summary");summary.click();expect(p.locator(".r5-product")).to_have_attribute("open","");n+=1
            p.keyboard.press("Escape");expect(summary).to_be_focused();assert not p.locator(".r5-product").evaluate("e=>e.open");n+=2
        return n
    def stages(p,c):
        n=0
        for stage in ("starting","startup","solo","team","growing","enterprise"):
            p.locator(f'input[name="business-stage-home"][value="{stage}"]').check();expect(p.locator("[data-stage-next]")).to_have_attribute("href","my-business.html?stage="+stage);n+=1
        p.locator("[data-stage-next]").click();expect(p.locator('[data-stage-panel="enterprise"]')).to_be_visible();n+=1
        for stage in ("starting","startup","solo","team","growing","enterprise"):
            p.locator(f'input[name="business-stage-detail"][value="{stage}"]').check();expect(p.locator(f'[data-stage-panel="{stage}"]')).to_be_visible();assert p.locator("[data-stage-panel]:visible").count()==1;n+=2
        for focus in ("customers","work","money","people","growth","stock","service","setup","scale"):
            btn=p.locator(f'[data-focus="{focus}"]');btn.click();expect(btn).to_have_attribute("aria-pressed","true");assert p.locator('[data-focus][aria-pressed="true"]').count()==1;n+=2
        return n
    def directory(p,c):
        n=0
        expect(p.locator(".occupation-card")).to_have_count(36);n+=1
        p.locator("#role-more").click();expect(p.locator(".occupation-card")).to_have_count(84);n+=1
        q=p.locator("#role-query");q.fill("plumber");expect(p.locator("#directory-results")).to_contain_text("Plumber");n+=1
        assert p.locator('#directory-results a[href="roles/plumber.html"]').count()>0;n+=1
        q.fill("zzzzzznotanoccupation123");expect(p.locator(".directory-suggestions")).to_be_visible();n+=1
        p.locator("#role-reset").click();expect(q).to_have_value("");expect(q).to_be_focused();expect(p.locator(".occupation-card")).to_have_count(36);n+=3
        expect(p.locator("#role-ofo-group")).to_be_disabled();n+=1
        p.locator("#role-group").select_option("repairs-installations-and-maintenance");assert p.locator(".occupation-card").count()>0;n+=1
        p.locator("#role-stage").select_option("solo");expect(p.locator("#directory-stage-note")).to_be_visible();n+=1
        d=p.evaluate("""()=>{const d=window.TURBINE_OCCUPATION_DATA;return {count:d.roles.length,unique:new Set(d.roles.map(r=>r.id)).size,bad:d.roles.filter(r=>!r.id||!r.name||!r.industryPage||!d.groups.some(g=>g.id===r.group)).length}}""")
        assert d=={"count":1824,"unique":1824,"bad":0},d;n+=3
        for role in ("constructor","__proto__","toString","ofo-999999"):
            ready(p,origin,"occupation.html?role="+role);expect(p.locator('meta[name="robots"]')).to_have_attribute("content","noindex, follow");n+=1
        ready(p,origin,"occupation.html?role=plumber&stage=solo");expect(p.locator("#occupation-profile")).to_contain_text("YOUR SELECTED CONTEXT");n+=1
        return n
    # R29P1: native fieldset disabled state is not a Playwright control-state
    # matcher. Verify native semantics AND every actual descendant control.
    def registration_closed(p):
        form=p.locator("#f500-registration-form")
        fields=form.locator("#f500-registration-fields")
        expect(fields).to_have_count(1)
        expect(fields).to_have_attribute("disabled","")
        assert fields.evaluate("e=>e instanceof HTMLFieldSetElement && e.disabled && e.matches(':disabled')"),"native registration fieldset is not disabled"
        controls=form.locator("input,select,textarea,button")
        expected={"f500-reg-name","f500-reg-email","f500-reg-business","f500-reg-stage","f500-reg-consent","f500-reg-submit"}
        actual=controls.evaluate_all("els=>els.map(e=>e.id)")
        assert len(actual)==len(expected) and set(actual)==expected,"unexpected registration control inventory"
        for control in controls.all():
            expect(control).to_be_disabled()
            assert control.evaluate("e=>e.matches(':disabled')"),"native form control not disabled"
        assert form.evaluate("e=>Array.from(new FormData(e).entries()).length===0"),"closed registration contains submittable data"
        expect(form.locator("#f500-reg-submit")).to_be_disabled()
        expect(p.locator("#f500-registration-status")).to_contain_text("Nothing can be submitted or stored")
        return 7+2*len(expected)
    def f500(p,c):
        n=0
        n+=registration_closed(p)
        vals=p.locator(".f500-cell").all_text_contents();assert vals==[f"{i:04d}" for i in range(1,501)];n+=1
        def fmt(cents):return "R"+format(cents/100,",.2f")
        for tier in (499,599,999,2499,4999):
            p.locator("#f500-tier").select_option(str(tier))
            for i,pct in enumerate((30,25,20,15,10),1):
                p.locator("#f500-wave").select_option(f"{i:02d}")
                price=tier*(100-pct)
                for field,value in (("price",price),("standard",tier*100),("year",price*12),("saving",(tier*100-price)*12)):
                    expect(p.locator("#f500-"+field)).to_have_text(fmt(value));n+=1
                if tier==4999:
                    expect(p.locator("#f500-standard-link")).to_have_attribute("href","pricing.html#enterprise-plan");n+=1
        for i in range(1,6):
            d=p.locator(f'.f500-wall-disclosure[data-wave="{i}"]')
            d.locator("summary").click();assert d.evaluate("e=>e.open");assert p.locator(".f500-wall-disclosure[open]").count()==1;n+=2
            expect(d.locator(".f500-cell").first).to_be_visible();n+=1
        assert p.evaluate("()=>TURBINE_Telemetry.connectWithConsent()") is False;n+=1
        assert p.evaluate("()=>TURBINE_Telemetry.inspect().some(e=>e.page==='founding-500.html'&&e.event==='page_view')");n+=1
        return n
    def pricing(p,c):
        n=0
        for i in p.locator("[data-retired-cost]").all():i.fill("100")
        p.locator("#cost-turbine").fill("499");p.locator("#cost-extra").fill("0");p.locator("#cost-migration").fill("0")
        def amount(id):
            s=p.locator("#"+id).inner_text()
            return round(float(s.replace("R","").replace("\u00a0","").replace("\u202f","").replace(" ","").replace(",",".")),2)
        for id,value in (("savings-current",800),("savings-new",499),("savings-monthly",301),("savings-annual",3612),("savings-first-year",3612)):
            assert amount(id)==value,(id,p.locator("#"+id).inner_text());n+=1
        p.locator("#cost-turbine").fill("-1");expect(p.locator("#cost-turbine")).to_have_attribute("aria-invalid","true");expect(p.locator("#savings-monthly")).to_have_text("—");n+=2
        p.locator("#savings-reset").click();expect(p.locator("#cost-turbine")).to_have_value("499");n+=1
        return n
    def preview_form(p,c):
        p.locator("#name").fill("Synthetic Test");p.locator("#email").fill("sample@example.invalid");p.locator("#organisation").fill("Synthetic Business")
        # Optional contact fields are local; fill required textareas if present.
        for node in p.locator("#enquiry textarea[required]").all():node.fill("Synthetic qualification only")
        p.locator("#enquiry button[type=submit]").click()
        expect(p.locator("#form-status")).to_contain_text("pass the local")
        assert p.evaluate("()=>TURBINE_Telemetry.inspect().some(e=>e.event==='contact_attempt_blocked')")
        assert p.evaluate("()=>TURBINE_Telemetry.connectWithConsent()") is False
        return 3
    def no_js(p,c):
        return registration_closed(p)
    def chapter(p,c):
        nav=p.locator("[data-chapters]");assert nav.count()==1
        toggle=nav.locator(".chapter-toggle")
        if toggle.is_visible():toggle.click();expect(nav.locator(".chapter-links")).to_be_visible()
        link=nav.locator('.chapter-links a[href^="#"]').first;href=link.get_attribute("href");link.click()
        assert p.evaluate("()=>location.hash")==href
        expect(p.locator(href)).to_be_attached()
        return 3
    def gallery(p,c):
        links=p.locator('main a[target="_blank"][href$=".png"]')
        if links.count()==0:raise AssertionError("no gallery links")
        n=0
        for a in links.all():
            href=a.get_attribute("href")
            with p.expect_popup() as pop:a.click()
            q=pop.value;q.wait_for_load_state("load")
            assert q.url==origin+"/"+href
            assert q.locator("img").first.evaluate("i=>i.complete&&i.naturalWidth>0")
            q.close();n+=2
        return n
    for name,path,fn in (("header","index.html",header),("business-stages","index.html",stages),("occupation-directory","occupations.html",directory),("founding-calculator-wall","founding-500.html",f500),("pricing-calculator","pricing.html",pricing),("trial-preview","trial.html",preview_form),("contact-preview","contact.html",preview_form),("chapter-navigation","platform.html",chapter),("product-gallery","experience.html",gallery)):
        case(name,path,fn)
    case("registration-without-js","founding-500.html",no_js,False)
    report={"viewport":[args.width,args.height],"cases":len(results),"passed":sum(x["status"]=="PASS" for x in results),"assertionsPassed":sum(x.get("assertions",0) for x in results),"results":results,"scope":"Representative interactive families; not every unique control on 100 pages"}
    (out/"interaction-report.json").write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
    print("R46_INTERACTION_RESULT "+json.dumps(report),flush=True)
    return report["passed"]==report["cases"]

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--width",type=int,required=True);ap.add_argument("--height",type=int,required=True)
    ap.add_argument("--axe",type=Path,required=True);ap.add_argument("--output",type=Path,required=True)
    ap.add_argument("--full-axe",action="store_true");ap.add_argument("--interactions",action="store_true")
    args=ap.parse_args();out=args.output.resolve();out.mkdir(parents=True,exist_ok=True)
    if ROOT==out or ROOT in out.parents:raise ValueError("evidence must remain outside source")
    handler=functools.partial(Handler,directory=str(ROOT))
    with http.server.ThreadingHTTPServer(("127.0.0.1",0),handler) as server:
        threading.Thread(target=server.serve_forever,daemon=True).start()
        origin="http://127.0.0.1:"+str(server.server_port)
        try:
            with sync_playwright() as p:
                browser=p.chromium.launch(headless=True)
                ok=interaction_job(browser,origin,args,out) if args.interactions else render_job(browser,origin,args,out)
                browser.close()
        finally:server.shutdown()
    if not ok:raise SystemExit(1)
if __name__=="__main__":main()

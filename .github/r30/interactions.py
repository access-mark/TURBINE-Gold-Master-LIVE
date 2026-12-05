"""R30 browser interaction acceptance. Local test server, no live forms or writes."""
import argparse,functools,http.server,importlib.util,json,re,subprocess,threading
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
ROOT=Path(__file__).resolve().parents[2]
spec=importlib.util.spec_from_file_location("r24qa",ROOT/".github/r24/experience_qualification.py")
qa=importlib.util.module_from_spec(spec);spec.loader.exec_module(qa)
PROFILES={"desktop":(1920,1080),"compact":(390,844),"reflow":(320,900)}
def main():
    a=argparse.ArgumentParser();a.add_argument("--engine",choices=("chromium","firefox","webkit"),required=True);a.add_argument("--output",type=Path,required=True);args=a.parse_args()
    out=args.output.resolve();assert ROOT!=out and ROOT not in out.parents;out.mkdir(parents=True,exist_ok=True)
    results=[]
    with http.server.ThreadingHTTPServer(("127.0.0.1",0),functools.partial(qa.Handler,directory=str(ROOT))) as server:
        threading.Thread(target=server.serve_forever,daemon=True).start();origin="http://127.0.0.1:"+str(server.server_port)
        try:
            with sync_playwright() as pw:
                browser=getattr(pw,args.engine).launch(headless=True)
                for profile,(w,h) in PROFILES.items():
                    for theme in ("dark","light"):
                        ctx,errors,blocked,bad,font=qa.make_context(browser,origin,w,h,theme)
                        p=ctx.new_page();n=0;key=profile+"-"+theme;issues=[]
                        try:
                            assert qa.ready(p,origin,"journeys.html"),"layout not settled"
                            nav=p.locator("[data-chapters]");links=nav.locator(".chapter-links a[href^='#']");toggle=nav.locator(".chapter-toggle")
                            expect(links).to_have_count(15);n+=1
                            assert p.evaluate("()=>document.documentElement.scrollWidth<=innerWidth+1"),"horizontal overflow";n+=1
                            if w<=1120:
                                expect(toggle).to_have_attribute("aria-expanded","false");toggle.focus();toggle.press("Enter");expect(toggle).to_have_attribute("aria-expanded","true");n+=2
                                links.nth(2).focus();links.nth(2).press("Escape");expect(toggle).to_be_focused();expect(toggle).to_have_attribute("aria-expanded","false");n+=2
                                toggle.press("Enter")
                            link=links.nth(6);target=link.get_attribute("href");link.focus();link.press("Enter")
                            expect(p).to_have_url(re.compile(re.escape(target)+"$"))
                            # Confirm the real destination is in the viewport before touching the compact toggle.
                            p.wait_for_function("""id=>{const e=document.querySelector(id),r=e.getBoundingClientRect(),header=document.querySelector('.header').getBoundingClientRect();return r.top>=header.bottom-2&&r.top<innerHeight&&r.bottom>header.bottom}""",arg=target,timeout=8000)
                            p.wait_for_timeout(400)
                            expect(nav.locator("a[aria-current=location]")).to_have_count(1);expect(nav.locator("a[aria-current=location]")).to_have_attribute("href",target);n+=4
                            expect(nav.locator(".chapter-position-count")).to_have_text("07 / 15");expect(nav.locator(".chapter-group-active")).to_have_text(re.compile("Run",re.I));n+=2
                            if w<=1120:
                                expect(toggle).to_have_attribute("aria-expanded","false");expect(p.locator(target)).to_be_focused();n+=2
                                # The compact menu is not sticky on every engine. Returning to the top
                                # deliberately changes the current section; verify the new state, not stale 07.
                                p.evaluate("()=>window.scrollTo(0,0)")
                                expect(nav.locator(".chapter-position-count")).to_have_text("01 / 15")
                                toggle.click();expect(toggle).to_have_attribute("aria-expanded","true")
                                expect(nav.locator("a[aria-current=location]")).to_have_attribute("href",links.first.get_attribute("href"));n+=3
                            assert p.evaluate("()=>matchMedia('(prefers-reduced-motion: reduce)').matches"),"motion setting missing"
                            assert p.locator(".chapter-pulse").evaluate("e=>e.getAnimations().length===0"),"pulse in reduced motion";n+=1
                            p.screenshot(path=str(out/(key+"-chapters.png")),animations="disabled")
                            assert qa.ready(p,origin,"index.html")
                            trigger=p.locator("#website-guide-trigger");panel=p.locator("#website-guide-panel");close=p.locator("#website-guide-close")
                            trigger.focus();trigger.press("Enter");expect(panel).to_be_visible();expect(close).to_be_focused();expect(trigger).to_have_attribute("aria-expanded","true");n+=3
                            close.press("Escape");expect(panel).to_be_hidden();expect(trigger).to_be_focused();n+=2
                            trigger.press("Enter");p.locator("#theme").focus();expect(panel).to_be_hidden();expect(p.locator("#theme")).to_be_focused();n+=2
                            trigger.focus();trigger.press("Enter");p.screenshot(path=str(out/(key+"-guide.png")),animations="disabled")
                            close.press("Enter");expect(panel).to_be_hidden();expect(trigger).to_be_focused();n+=2
                            assert p.evaluate("()=>document.documentElement.scrollWidth<=innerWidth+1"),"home horizontal overflow";n+=1
                        except Exception as e:
                            issues.append(str(e));p.screenshot(path=str(out/(key+"-failure.png")),animations="disabled")
                        finally:
                            issues+=errors+blocked+bad+font;ctx.close()
                        row={"profile":profile,"theme":theme,"assertions":n,"issues":issues,"pass":not issues};results.append(row);print("R30_PAIR "+json.dumps(row),flush=True)
                browser.close()
        finally:server.shutdown()
    result={"engine":args.engine,"source":subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT,text=True).strip(),"expected":6,"passed":sum(x["pass"] for x in results),"rows":results,"scope":"Emulated viewports including 320 CSS px reflow; not physical devices or browser zoom certification."}
    (out/"interaction.json").write_text(json.dumps(result,indent=2)+"\n");print("R30_RESULT "+json.dumps({k:v for k,v in result.items() if k!="rows"}),flush=True)
    if result["passed"]!=6:raise SystemExit(1)
if __name__=="__main__":main()

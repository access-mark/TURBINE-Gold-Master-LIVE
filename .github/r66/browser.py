"""Integrated R66 checks. Standard loopback server and native browser state."""
import importlib.util,json,sys
from contextlib import ExitStack
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[2]
out=Path(sys.argv[1]);out.mkdir(parents=True,exist_ok=True)
axe=Path(sys.argv[2])
spec=importlib.util.spec_from_file_location("lab",ROOT/".github/r26/performance_lab.py")
lab=importlib.util.module_from_spec(spec);spec.loader.exec_module(lab)
results=[]
def no_overlap(a,b):
    return a["x"]+a["width"]<=b["x"] or b["x"]+b["width"]<=a["x"] or a["y"]+a["height"]<=b["y"] or b["y"]+b["height"]<=a["y"]
with ExitStack() as stack,sync_playwright() as pw:
    origin=lab.start_server(stack,ROOT)
    browser=pw.chromium.launch(headless=True)
    for name,w,h,motion,save in [("desktop",1920,1080,"no-preference",False),("laptop",1440,900,"no-preference",False),("common-laptop",1366,768,"no-preference",False),("compact-laptop",1280,720,"no-preference",False),("desktop-zoom-equivalent",1280,800,"no-preference",False),("mobile",390,844,"no-preference",False),("small-mobile",320,568,"no-preference",False),("reduced-motion",1920,1080,"reduce",False),("save-data",1920,1080,"no-preference",True)]:
        ctx=browser.new_context(viewport={"width":w,"height":h},reduced_motion=motion,service_workers="block")
        if save:ctx.add_init_script("Object.defineProperty(navigator,'connection',{value:{saveData:true,effectiveType:'4g'}})")
        page=ctx.new_page();errors=[];requests=[]
        page.on("pageerror",lambda e:errors.append(str(e)))
        page.on("request",lambda r:requests.append(r.url))
        page.goto(origin+"/index.html",wait_until="load")
        page.wait_for_timeout(1600)
        panel=page.locator("#r66-film");launch=page.locator("#r66-film-launch")
        assert launch.is_visible(),name+" launcher"
        auto=panel.is_visible()
        if name in ("desktop","laptop","common-laptop"):assert auto,name+" first-visit cinematic welcome absent"
        assert launch.get_attribute("href")=="assets/turbine-film-r66.mp4",name+" static media fallback"
        assert not any(u.endswith("turbine-film-r66.mp4") for u in requests),name+" unsolicited video bytes"
        if name in ("mobile","small-mobile","reduced-motion","save-data"):assert not auto,name+" automatic poster"
        if not auto:launch.click()
        assert panel.is_visible() and launch.get_attribute("aria-expanded")=="true"
        page.wait_for_function("document.querySelector('#r66-film img').naturalWidth>0")
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1"),name+" overflow"
        if "r66-film--docked" in (panel.get_attribute("class") or ""):
            box=panel.bounding_box()
            for sel in [".f500-actions",".header","#r66-film-launch"]:
                other=page.locator(sel).first.bounding_box()
                assert not other or no_overlap(box,other),name+" overlap "+sel
        page.screenshot(path=str(out/(name+"-poster.png")))
        page.add_script_tag(path=str(axe))
        audit=page.evaluate("async()=>{const r=await axe.run(document.querySelector('#r66-film'));return r.violations}")
        (out/(name+"-axe.json")).write_text(json.dumps(audit,indent=2))
        assert not [v for v in audit if v["impact"] in ("critical","serious")],name+" film axe: "+json.dumps([{"id":v["id"],"nodes":[{"target":n["target"],"failureSummary":n.get("failureSummary")} for n in v["nodes"]]} for v in audit if v["impact"] in ("critical","serious")])
        from re import compile as regex
        assert panel.get_by_role("button",name=regex(r"Play film.*35 seconds")).count()==1,name+" native visible play label"
        page.locator("[data-r66-play]").click()
        page.wait_for_function("document.querySelector('#r66-film video')?.currentTime>0.1",timeout=20000)
        assert page.locator("#r66-film video").evaluate("(v)=>v.controls&&v.muted&&v.playsInline")
        assert any(u.endswith("turbine-film-r66.mp4") for u in requests)
        # Play to the real end on one profile; use an actual seek for other profiles.
        if name=="desktop":
            page.locator("#r66-film video").evaluate("(v)=>v.playbackRate=4")
            page.wait_for_function("!document.querySelector('.r66-film__end').hidden",timeout=25000)
            assert panel.locator("a[href='product-stack.html']").is_visible()
            assert panel.locator("a[href='founding-500.html']").is_visible()
            page.screenshot(path=str(out/"desktop-end.png"))
            page.locator("[data-r66-replay]").click()
            page.wait_for_function("document.querySelector('#r66-film video')?.readyState>=2",timeout=15000)
        page.locator("[data-r66-close]").click()
        assert not panel.is_visible() and page.locator("#r66-film video").count()==0
        assert launch.evaluate("(b)=>document.activeElement===b")
        assert page.evaluate("sessionStorage.getItem('turbine.r66.p2.film.welcome')")=="1"
        page.reload(wait_until="load");page.wait_for_timeout(1600)
        assert not panel.is_visible(),name+" repeat welcome"
        launch.click();page.keyboard.press("Escape");assert not panel.is_visible()
        launch.click()
        page.route("**/turbine-film-r66.mp4",lambda r:r.abort())
        page.locator("[data-r66-play]").click()
        page.locator(".r66-film__fallback").wait_for(state="visible",timeout=15000)
        assert not errors,errors
        results.append({"profile":name,"autoPoster":auto,"mediaDeferred":True,"playback":True,"close":True,"session":True,"escape":True,"failureFallback":True,"overflow":False})
        ctx.close()
    # No JS must not mean no film: exercise native fallback at common laptop size.
    ctx=browser.new_context(viewport={"width":1366,"height":768},java_script_enabled=False)
    page=ctx.new_page();requests=[]
    page.on("request",lambda r:requests.append(r.url))
    page.goto(origin+"/index.html",wait_until="load")
    launch=page.locator("#r66-film-launch")
    assert launch.is_visible() and launch.get_attribute("href")=="assets/turbine-film-r66.mp4"
    assert not any("turbine-film-r66.mp4" in u for u in requests)
    page.screenshot(path=str(out/"no-js-fallback.png"))
    results.append({"profile":"no-js","staticFallback":True,"mediaDeferred":True})
    ctx.close()
    # Incidental mouse movement must not suppress first-visit welcome.
    ctx=browser.new_context(viewport={"width":1366,"height":768})
    page=ctx.new_page()
    page.goto(origin+"/index.html",wait_until="domcontentloaded")
    page.mouse.move(100,150)
    page.locator("#r66-film").wait_for(state="visible",timeout=5000)
    page.screenshot(path=str(out/"laptop-first-visit.png"))
    ctx.close()
    browser.close()
(out/"result.json").write_text(json.dumps(results,indent=2))
print("R66_BROWSER_RESULT "+json.dumps(results))

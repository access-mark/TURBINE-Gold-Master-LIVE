"""R52: viewport-independent proof that the gold CTA cannot overlay page content on narrow screens."""
import argparse, functools, http.server, importlib.util, json, re, threading, time
from pathlib import Path
from playwright.sync_api import sync_playwright, expect

ROOT=Path(__file__).resolve().parents[2]
spec=importlib.util.spec_from_file_location("qa",ROOT/".github/r46/experience_qualification.py")
qa=importlib.util.module_from_spec(spec);spec.loader.exec_module(qa)
PAGES=("trade-partnerships.html","index.html","pricing.html","enterprise.html","contact.html","getting-started.html","my-business.html","founding-500.html","trial.html","roles/plumber.html")
PROFILES=((320,900),(390,844),(600,900),(768,1024),(1024,360),(1536,900),(1920,1080))
def require(ok,msg):
    if not ok:raise AssertionError(msg)
def measure(page,path,width,height):
    raw=(ROOT/path).read_text(encoding="utf-8")
    expected=len(re.findall(r'<a\b[^>]*class="[^"]*\btrial-launch\b[^"]*"[^>]*>',raw))
    require(expected in (0,1),"unexpected source CTA count")
    launch=page.locator(".trial-launch")
    expect(launch).to_have_count(expected)
    if expected:
        value=launch.evaluate("""e=>{
          const r=e.getBoundingClientRect(), m=document.querySelector('main'), b=m.getBoundingClientRect(), s=getComputedStyle(e);
          return {position:s.position,visibility:s.visibility,width:r.width,height:r.height,left:r.left,right:r.right,bottom:r.bottom,mainTop:b.top,viewport:innerWidth,precedes:!!(e.compareDocumentPosition(m)&Node.DOCUMENT_POSITION_FOLLOWING)};
        }""")
        flow=width<=768 or height<=384
        require(value["position"]==("relative" if flow else "fixed"),"wrong CTA positioning")
        require(value["visibility"]=="visible" and value["width"]>0 and value["height"]>=44,"CTA not visible or usable: "+json.dumps(value))
        require(value["left"]>=-1 and value["right"]<=width+1,"CTA horizontal overflow")
        if flow:
            require(value["precedes"] and value["bottom"]<=value["mainTop"]+1,"CTA overlaps main content")
    else:value=None
    require(page.evaluate("()=>document.documentElement.scrollWidth<=innerWidth+1"),"page horizontal overflow")
    if path=="pricing.html":
        links=page.locator(".price-plan-links a")
        expect(links).to_have_count(7)
        expected_hrefs=["founding-500.html?tier=499#f500-offer","founding-500.html?tier=599#f500-offer","startups.html","founding-500.html?tier=999#f500-offer","founding-500.html?tier=2499#f500-offer","founding-500.html?tier=4999#f500-offer","enterprise.html"]
        require(links.evaluate_all("els=>els.map(e=>e.getAttribute('href'))")==expected_hrefs,"R65L exact pricing-link inventory")
        arrows=links.evaluate_all("""els=>els.map(e=>{
          const n=e.firstChild,t=n.textContent,i=t.length-1;
          const a=document.createRange(),b=document.createRange();
          a.setStart(n,i);a.setEnd(n,i+1);b.setStart(n,i-2);b.setEnd(n,i-1);
          return {text:t,delta:Math.abs(a.getBoundingClientRect().top-b.getBoundingClientRect().top)};
        })""")
        require(all(x["text"].endswith("\u00a0→") and x["delta"]<=1.5 for x in arrows),"orphan pricing arrow")
    return value
def await_geometry_ready(page):
    # Do not await a page-side requestAnimationFrame or font promise.
    # Those callbacks can remain pending, especially in a script-disabled context.
    # Poll synchronous observations with a finite deadline. An unresolved font
    # or unstable layout remains a failure, never a fallback success.
    deadline=time.monotonic()+15
    previous=None
    same=0
    while time.monotonic()<deadline:
        current=page.evaluate("""()=>{
          const boxes=[...document.querySelectorAll('.header,.head-inner,main,.trial-launch,.price-plan-links')].map(e=>{
            const r=e.getBoundingClientRect();
            return [r.x,r.y,r.width,r.height];
          });
          return {fonts:document.fonts.status,width:document.documentElement.scrollWidth,
                  height:document.documentElement.scrollHeight,boxes};
        }""")
        if current["fonts"]=="loaded":
            same=same+1 if current==previous else 1
            if same>=3:return
        else:same=0
        previous=current
        page.wait_for_timeout(100)
    raise AssertionError("font/layout readiness deadline exceeded at "+page.url)

def page_case(browser,origin,path,w,h,theme,out,js=True,interactive=False):
    c,errors,blocked,bad,font=qa.make_context(browser,origin,w,h,theme,js=js)
    try:
        p=c.new_page()
        response=p.goto(origin+"/"+path,wait_until="load",timeout=30000)
        require(response and (response.status==200 or (path=="404.html" and response.status==404)),"navigation failure")
        await_geometry_ready(p)
        # The campaign's hero may hide a fixed desktop CTA, but must never
        # suppress the normal-flow CTA. Prove the original desktop behaviour
        # and the mobile behaviour rather than ignoring the homepage.
        if js and path=="index.html":
            p.wait_for_function("()=>document.documentElement.classList.contains('f500-campaign-in-view')",timeout=10000)
            home_launch=p.locator(".trial-launch")
            fixed=w>768 and h>384
            if fixed:
                require(home_launch.evaluate("e=>{const s=getComputedStyle(e);return s.position==='fixed'&&s.visibility==='hidden'&&s.pointerEvents==='none'}"),"desktop campaign suppression lost")
                p.evaluate("()=>window.scrollTo(0,document.documentElement.scrollHeight)")
                p.wait_for_function("()=>!document.documentElement.classList.contains('f500-campaign-in-view')",timeout=10000)
                await_geometry_ready(p)
                require(home_launch.evaluate("e=>getComputedStyle(e).visibility==='visible'"),"desktop CTA did not return after leaving campaign")
            else:
                expect(home_launch).to_be_visible()
                require(home_launch.evaluate("e=>{const s=getComputedStyle(e);return s.position==='relative'&&s.visibility==='visible'&&s.pointerEvents!=='none'}"),"campaign incorrectly suppresses in-flow CTA")
        result=measure(p,path,w,h)
        if interactive and result and w<=768:
            launch=p.locator(".trial-launch")
            launch.evaluate("e=>e.scrollIntoView({block:'center',behavior:'instant'})")
            launch.click(trial=True,timeout=10000)
            if js and path=="index.html":
                launch.click();expect(p).to_have_url(re.compile(r"/trial\.html#request$"))
            if js and path=="pricing.html":
                link=p.locator("#enterprise-plan [data-price-amount]")
                link.click();expect(p.locator("#cost-turbine")).to_have_value("4999")
            if js and path=="enterprise.html":
                launch.click();expect(p).to_have_url(re.compile(r"/enterprise\.html#enterprise-discovery$"))
                p.locator('#enterprise-discovery a[href="pricing.html#capacity-packs"]').click()
                expect(p).to_have_url(re.compile(r"/pricing\.html#capacity-packs$"))
            if js and path=="trade-partnerships.html":
                launch.click();expect(p).to_have_url(re.compile(r"/trade-partnerships\.html#how-partnerships-work$"))
                expect(p.locator("#how-partnerships-work")).to_be_visible()
        if interactive and w in (390,1536) and js and path in ("index.html","pricing.html","enterprise.html","contact.html","trade-partnerships.html"):
            p.goto(origin+"/"+path,wait_until="load",timeout=30000)
            p.screenshot(path=str(out/f"{path[:-5]}-{w}-{theme}.png"),animations="disabled",timeout=20000)
        require(not(errors or blocked or bad or font),"browser or request failures: "+str((errors,blocked,bad,font)))
        return {"page":path,"viewport":[w,h],"theme":theme,"js":js,"pass":True,"cta":result}
    finally:c.close()
def main():
    a=argparse.ArgumentParser();a.add_argument("--engine",choices=("chromium","firefox","webkit"),required=True);a.add_argument("--output",type=Path,required=True);args=a.parse_args()
    out=args.output.resolve();require(out!=ROOT and ROOT not in out.parents,"external evidence required");out.mkdir(parents=True,exist_ok=True)
    public=sorted(p.relative_to(ROOT).as_posix() for p in ROOT.rglob("*.html") if not any(x.startswith(".") for x in p.relative_to(ROOT).parts))
    require(len(public)==100,"public inventory changed")
    # Chromium checks every public page at the reported mobile width.
    cases=[(path,390,844,"dark",True,False) for path in public] if args.engine=="chromium" else []
    # Every engine checks both themes, narrow/tablet/short/desktop profiles and the primary commercial pages.
    for w,h in PROFILES:
        for theme in ("dark","light"):
            for path in ("index.html","pricing.html","enterprise.html","contact.html","trade-partnerships.html"):
                cases.append((path,w,h,theme,True,True))
    for path in PAGES:
        cases.append((path,390,844,"dark",False,False))
    rows=[]
    with http.server.ThreadingHTTPServer(("127.0.0.1",0),functools.partial(qa.Handler,directory=str(ROOT))) as server:
        threading.Thread(target=server.serve_forever,daemon=True).start();origin="http://127.0.0.1:"+str(server.server_port)
        try:
            with sync_playwright() as pw:
                browser=getattr(pw,args.engine).launch(headless=True)
                for path,w,h,theme,js,interactive in cases:
                    print("R52_CTA_START "+json.dumps({"page":path,"viewport":[w,h],"theme":theme,"js":js,"interactive":interactive}),flush=True)
                    try:row=page_case(browser,origin,path,w,h,theme,out,js,interactive)
                    except Exception as e:row={"page":path,"viewport":[w,h],"theme":theme,"js":js,"pass":False,"error":str(e)}
                    rows.append(row);print("R52_CTA_CASE "+json.dumps(row),flush=True)
                    (out/"cta.json").write_text(json.dumps(rows,indent=2))
                browser.close()
        finally:server.shutdown()
    passed=sum(r["pass"] for r in rows)
    print("R58_CTA_RESULT "+json.dumps({"engine":args.engine,"expected":len(cases),"passed":passed}),flush=True)
    require(passed==len(cases),"CTA regression qualification failed")
if __name__=="__main__":main()

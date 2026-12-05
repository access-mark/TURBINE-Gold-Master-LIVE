"""R47: measured enterprise section spacing, adoption and six-step journey geometry."""
import argparse
import functools
import http.server
import json
import threading
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]

class Handler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *_):
        pass

def require(condition, message):
    if not condition:
        raise AssertionError(message)

def near(a, b, tolerance=1.5):
    return abs(a-b) <= tolerance

def load(page, origin, path):
    response = page.goto(origin + "/" + path, wait_until="domcontentloaded", timeout=30000)
    require(response and response.status == 200, "navigation failed: " + path)
    page.evaluate("""async () => {
      await Promise.race([document.fonts.ready, new Promise(r => setTimeout(r, 10000))]);
      await new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)));
    }""")

def measure(page):
    return page.locator("#enterprise-discovery").evaluate("""s => {
      const list = s.querySelector('.enterprise-adoption-steps');
      const actions = s.querySelector('.enterprise-adoption-actions');
      const rect = e => {
        const r = e.getBoundingClientRect();
        return {left:r.left, right:r.right, top:r.top, bottom:r.bottom, width:r.width, height:r.height};
      };
      const panels = [...actions.children];
      return {
        wrap: rect(s.querySelector('.wrap')),
        list: rect(list),
        cards: [...list.children].map(rect),
        actions: rect(actions),
        panels: panels.map(rect),
        buttons: panels.map(e => rect(e.querySelector('.btn'))),
        headings: panels.map(e => ({tag:e.querySelector('h3').tagName, size:parseFloat(getComputedStyle(e.querySelector('h3')).fontSize)})),
        sectionHeading:parseFloat(getComputedStyle(s.querySelector('.section-head h2')).fontSize),
        gap:parseFloat(getComputedStyle(list).columnGap),
        rowGap:parseFloat(getComputedStyle(list).rowGap),
        actionGap:parseFloat(getComputedStyle(actions).columnGap),
        columns:getComputedStyle(list).gridTemplateColumns.split(/\\s+/).length,
        actionColumns:getComputedStyle(actions).gridTemplateColumns.split(/\\s+/).length,
        width:document.documentElement.scrollWidth,
        viewport:innerWidth,
        theme:document.documentElement.dataset.theme || 'dark',
        font:[...document.fonts].some(f=>f.family.replace(/["']/g,'')==='DM Sans' && f.status==='loaded')
      };
    }""")

def run_case(browser, origin, width, height, theme, out):
    context = browser.new_context(viewport={"width": width, "height": height}, device_scale_factor=1, reduced_motion="reduce", service_workers="block")
    unexpected = []
    def route(r):
        from urllib.parse import urlsplit
        url = urlsplit(r.request.url)
        if r.request.method in ("GET","HEAD") and (r.request.url.startswith(origin+"/") or (url.scheme=="https" and url.hostname in ("fonts.googleapis.com","fonts.gstatic.com"))):
            r.continue_()
        else:
            unexpected.append((r.request.method, url.hostname, url.path))
            r.abort()
    context.route("**/*", route)
    context.add_init_script("try{localStorage.setItem('turbine-theme',"+json.dumps(theme)+")}catch(e){}")
    page = context.new_page()
    page.set_default_timeout(15000)
    errors=[]
    page.on("pageerror", lambda e: errors.append(str(e)))
    try:
        load(page, origin, "enterprise.html#enterprise-discovery")
        m = measure(page)
        columns = 4 if width > 1120 else 2 if width > 580 else 1
        require(m["theme"] == theme, "theme")
        require(m["font"], "DM Sans not loaded")
        require(m["width"] <= width+1, "horizontal overflow")
        require(len(m["cards"]) == 4 and m["columns"] == columns, "wrong adoption column count")
        require(near(m["list"]["left"], m["wrap"]["left"]) and near(m["list"]["right"], m["wrap"]["right"]), "grid not full width")
        require(near(m["list"]["left"],m["actions"]["left"]) and near(m["list"]["right"],m["actions"]["right"]), "grid/panel edges differ")
        require(m["gap"] >= 12 and near(m["gap"], m["actionGap"]), "inconsistent horizontal gutter")
        require(near(m["actions"]["top"]-m["list"]["bottom"],m["rowGap"]) and m["rowGap"] >= 12, "missing vertical gutter")
        for i in range(0, 4, columns):
            row=m["cards"][i:i+columns]
            require(near(row[0]["left"],m["list"]["left"]) and near(row[-1]["right"],m["list"]["right"]), "empty or uneven grid row")
            require(all(near(c["width"],row[0]["width"]) for c in row), "unequal card widths")
            require(all(near(c["top"],row[0]["top"]) and near(c["bottom"],row[0]["bottom"]) for c in row), "misaligned cards")
        require(all(h["tag"]=="H3" and h["size"]<m["sectionHeading"] for h in m["headings"]), "panel heading hierarchy")
        require(len(m["panels"])==2, "missing panels")
        if m["actionColumns"]==2:
            require(near(m["panels"][0]["width"],m["panels"][1]["width"]), "unequal action panel widths")
            require(near(m["buttons"][0]["bottom"],m["buttons"][1]["bottom"]), "misaligned panel CTAs")
        else:
            require(m["panels"][1]["top"]-m["panels"][0]["bottom"]>=12, "stacked panel gutter")
        for button,panel in zip(m["buttons"],m["panels"]):
            require(button["left"]>=panel["left"] and button["right"]<=panel["right"]+1, "CTA overflow")
        if width in (1920,390):
            page.locator("#enterprise-discovery").screenshot(path=str(out/f"enterprise-{width}-{theme}.png"), animations="disabled",timeout=20000)
        # Check every enterprise section's heading/grid separation and both scope follow-ups.
        sections = page.evaluate("""() => [...document.querySelectorAll('main section[aria-labelledby^="enterprise-"]')].map(s=>{
          const wrap=s.querySelector('.wrap');
          const head=wrap.querySelector(':scope > .section-head');
          const grid=wrap.querySelector(':scope > .three, :scope > .two, :scope > .enterprise-adoption-steps');
          const follow=wrap.querySelector(':scope > .enterprise-scope-followup');
          const rect=e=>{if(!e)return null;const r=e.getBoundingClientRect();return {left:r.left,right:r.right,top:r.top,bottom:r.bottom,width:r.width,height:r.height}};
          const note=follow?.querySelector('.enterprise-scope-note');
          const actions=follow?.querySelector('.enterprise-scope-actions');
          return {section:s.getAttribute('aria-labelledby'),wrap:rect(wrap),head:rect(head),grid:rect(grid),
            follow:rect(follow),note:rect(note),actions:rect(actions),buttons:actions?[...actions.children].map(rect):[],
            gridGap:parseFloat(getComputedStyle(grid).rowGap),followGap:follow?parseFloat(getComputedStyle(follow).rowGap):null,
            noteSize:note?parseFloat(getComputedStyle(note).fontSize):null};
        })""")
        require(len(sections)==6, "enterprise section inventory changed")
        followups=[s for s in sections if s["follow"]]
        require(len(followups)==2, "scope note inventory changed")
        for s in sections:
            require(s["head"] and s["grid"], "missing heading or grid: "+s["section"])
            require(s["grid"]["top"]-s["head"]["bottom"]>=12, "heading touches grid: "+s["section"])
            require(near(s["grid"]["left"],s["wrap"]["left"]) and near(s["grid"]["right"],s["wrap"]["right"]), "section grid not full width: "+s["section"])
        for s in followups:
            require(s["note"] is not None and s["noteSize"]>=14, "scope note missing or too small")
            require(near(s["follow"]["top"]-s["grid"]["bottom"],s["gridGap"]) and s["gridGap"]>=12, "scope note touches preceding grid")
            require(near(s["note"]["top"],s["follow"]["top"]) and near(s["note"]["left"],s["grid"]["left"]), "scope note misalignment")
            require(near(s["followGap"],s["gridGap"]), "inconsistent follow-up spacing")
            if s["section"]=="enterprise-ecosystem-heading":
                require(s["actions"] and len(s["buttons"])==3,"partnership action inventory changed")
                require(near(s["actions"]["top"]-s["note"]["bottom"],s["followGap"]), "partnership action spacing")
                for i,b in enumerate(s["buttons"]):
                    require(b["left"]>=s["actions"]["left"]-1 and b["right"]<=s["actions"]["right"]+1, "partnership CTA overflow")
                    for a in s["buttons"][:i]:
                        require(a["right"]<=b["left"]+1 or b["right"]<=a["left"]+1 or a["bottom"]<=b["top"]+1 or b["bottom"]<=a["top"]+1, "overlapping partnership CTAs")
            else:
                require(s["section"]=="enterprise-model-heading" and not s["actions"], "unexpected scope-note section")
        if width in (1920,390):
            page.locator("#enterprise-ecosystem").screenshot(path=str(out/f"ecosystem-{width}-{theme}.png"),animations="disabled",timeout=20000)
            page.locator('section[aria-labelledby="enterprise-model-heading"]').screenshot(path=str(out/f"model-{width}-{theme}.png"),animations="disabled",timeout=20000)
        # Existing six-step business journeys must form complete, balanced rows.
        load(page, origin, "my-business.html?stage=enterprise")
        original=page.locator('[data-stage-panel="enterprise"] .business-day-steps')
        require(original.is_visible(), "existing enterprise journey hidden")
        require(original.locator(":scope > li").count()==6, "existing journey lost a step")
        expected=6 if width>=1500 else 3 if width>580 else 1
        require(original.evaluate("e=>getComputedStyle(e).gridTemplateColumns.split(/\\s+/).length")==expected, "six-step journey grid not balanced")
        journey=original.evaluate("""e=>{const r=x=>{const b=x.getBoundingClientRect();return {left:b.left,right:b.right,top:b.top,bottom:b.bottom,width:b.width}};return {grid:r(e),cards:[...e.children].map(r)}}""")
        for i in range(0,6,expected):
            row=journey["cards"][i:i+expected]
            require(near(row[0]["left"],journey["grid"]["left"]) and near(row[-1]["right"],journey["grid"]["right"]),"six-step journey has unused columns")
            require(all(near(c["width"],row[0]["width"]) and near(c["top"],row[0]["top"]) for c in row),"six-step journey misalignment")
        require(not errors and not unexpected, "unexpected browser errors or requests: "+str((errors,unexpected)))
        return {"width":width,"height":height,"theme":theme,"pass":True,"layout":m,"sections":sections,"originalColumns":expected}
    finally:
        context.close()

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--engine",choices=("chromium","firefox","webkit"),required=True)
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    out=args.output.resolve()
    require(ROOT not in out.parents and out!=ROOT,"evidence must be external")
    out.mkdir(parents=True,exist_ok=True)
    profiles=[(1920,1080),(1440,900),(1120,900),(768,1024),(580,900),(390,844),(320,900)] if args.engine=="chromium" else [(1920,1080),(390,844)]
    rows=[]
    with http.server.ThreadingHTTPServer(("127.0.0.1",0),functools.partial(Handler,directory=str(ROOT))) as server:
        threading.Thread(target=server.serve_forever,daemon=True).start()
        origin="http://127.0.0.1:"+str(server.server_port)
        try:
            with sync_playwright() as pw:
                browser=getattr(pw,args.engine).launch(headless=True)
                for w,h in profiles:
                    for theme in ("dark","light"):
                        try:
                            row=run_case(browser,origin,w,h,theme,out)
                        except Exception as e:
                            row={"width":w,"height":h,"theme":theme,"pass":False,"error":str(e)}
                        rows.append(row)
                        print("R48_GEOMETRY "+json.dumps(row),flush=True)
                        (out/"geometry.json").write_text(json.dumps(rows,indent=2)+"\n")
                browser.close()
        finally:
            server.shutdown()
    passed=sum(r["pass"] for r in rows)
    print("R48_RESULT "+json.dumps({"engine":args.engine,"passed":passed,"expected":len(profiles)*2}),flush=True)
    require(passed==len(profiles)*2,"geometry qualification incomplete")
if __name__=="__main__":
    main()

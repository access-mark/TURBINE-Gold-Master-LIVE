"""R51P1: measure pricing-card alignment and responsive geometry."""
import argparse, functools, http.server, json, threading
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT=Path(__file__).resolve().parents[2]
IDS=["sole-proprietor-plan","startup-plan","small-business-plan","growing-business-plan","enterprise-plan"]
PRICES=["R499","R599","R999","R2,499","R4,999"]
class Handler(http.server.SimpleHTTPRequestHandler):
    def log_message(self,*args):pass
def require(ok,message):
    if not ok:raise AssertionError(message)
def near(a,b,tolerance=1.5):return abs(a-b)<=tolerance
def case(browser,origin,w,h,theme,out):
    ctx=browser.new_context(viewport={"width":w,"height":h},device_scale_factor=1,reduced_motion="reduce",service_workers="block")
    errors=[];unexpected=[]
    def route(r):
        from urllib.parse import urlsplit
        u=urlsplit(r.request.url)
        if r.request.method in ("GET","HEAD") and (r.request.url.startswith(origin+"/") or (u.scheme=="https" and u.hostname in ("fonts.googleapis.com","fonts.gstatic.com"))):r.continue_()
        else:unexpected.append((r.request.method,u.hostname,u.path));r.abort()
    ctx.route("**/*",route)
    ctx.add_init_script("try{localStorage.setItem('turbine-theme',"+json.dumps(theme)+")}catch(e){}")
    p=ctx.new_page();p.on("pageerror",lambda e:errors.append(str(e)))
    try:
        response=p.goto(origin+"/pricing.html#sole-proprietor-plan",wait_until="domcontentloaded",timeout=30000)
        require(response and response.status==200,"pricing navigation")
        p.evaluate("""async()=>{await Promise.race([document.fonts.ready,new Promise(r=>setTimeout(r,10000))]);await new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))}""")
        data=p.evaluate("""()=>{
          const grid=document.querySelector('.price-segment-grid');
          const rect=e=>{const r=e.getBoundingClientRect();return {left:r.left,right:r.right,top:r.top,bottom:r.bottom,width:r.width,height:r.height}};
          return {grid:rect(grid),columns:getComputedStyle(grid).gridTemplateColumns.split(/\\s+/).length,viewport:innerWidth,width:document.documentElement.scrollWidth,theme:document.documentElement.dataset.theme||'dark',
            font:[...document.fonts].some(f=>f.family.replace(/["']/g,'')==='DM Sans'&&f.status==='loaded'),
            cards:[...grid.children].map(c=>{const q=s=>c.querySelector(s),li=[...c.querySelectorAll('.value-checks li')],links=[...c.querySelectorAll('.price-plan-links a')];
              return {id:c.id,box:rect(c),eyebrow:rect(q('.eyebrow')),heading:rect(q('h2')),description:rect(q(':scope > p')),amount:rect(q('.price-figure strong')),unit:rect(q('.price-figure span')),capacity:li.map(rect),cta:rect(q('[data-price-amount]')),links:links.map(rect),price:q('.price-figure strong').textContent,hrefs:links.map(a=>a.getAttribute('href'))};
            })};
        }""")
        require(data["theme"]==theme and data["font"],"theme/font not established")
        require(data["width"]<=w+1,"page horizontal overflow")
        cards=data["cards"]
        require([c["id"] for c in cards]==IDS and [c["price"] for c in cards]==PRICES,"plan inventory or prices changed")
        columns=5 if w>=1500 else 2 if w>=704 else 1
        require(data["columns"]==columns,"unexpected pricing columns")
        rows=[]
        for c in cards:
            if not rows or not near(c["box"]["top"],rows[-1][0]["box"]["top"]):rows.append([c])
            else:rows[-1].append(c)
        require([len(row) for row in rows]==([5] if columns==5 else [2,2,1] if columns==2 else [1]*5),"unexpected card arrangement")
        for row in rows:
            ref=row[0]
            require(near(row[0]["box"]["left"],data["grid"]["left"]) and near(row[-1]["box"]["right"],data["grid"]["right"]),"row does not fill grid")
            for c in row:
                require(near(c["box"]["height"],ref["box"]["height"]) and near(c["box"]["width"],ref["box"]["width"]),"unequal card dimensions")
                for k in ("eyebrow","heading","description","amount","unit","cta"):
                    require(near(c[k]["top"],ref[k]["top"]),f"{c['id']}: {k} out of alignment")
                require(len(c["capacity"])==3,"capacity inventory")
                for i in range(3):
                    require(near(c["capacity"][i]["top"],ref["capacity"][i]["top"]),f"{c['id']}: allowance row {i+1} out of alignment")
                require(c["links"] and near(c["links"][0]["top"],ref["links"][0]["top"]),"secondary link alignment")
                ordered=[c[k] for k in ("eyebrow","heading","description","amount","unit")]+c["capacity"]+[c["cta"]]+c["links"]
                for a,b in zip(ordered,ordered[1:]):
                    require(a["bottom"]<=b["top"]+1,f"{c['id']}: overlapping content rows")
                for r in ordered:
                    require(r["left"]>=c["box"]["left"]-1 and r["right"]<=c["box"]["right"]+1 and r["top"]>=c["box"]["top"]-1 and r["bottom"]<=c["box"]["bottom"]+1,f"{c['id']}: card content overflow")
        require(cards[1]["hrefs"]==["founding-500.html?tier=599#f500-offer","startups.html"],"startup routes lost")
        require(cards[-1]["hrefs"]==["enterprise.html"],"enterprise route lost")
        require(not unexpected and not errors,"unexpected browser requests or errors: "+str((unexpected,errors)))
        if w in (1920,1536,390):
            p.locator(".price-segment-grid").screenshot(path=str(out/f"pricing-{w}-{theme}.png"),animations="disabled",timeout=20000)
        return {"viewport":[w,h],"theme":theme,"pass":True,"geometry":data}
    finally:ctx.close()
def main():
    a=argparse.ArgumentParser();a.add_argument("--engine",choices=("chromium","firefox","webkit"),required=True);a.add_argument("--output",type=Path,required=True);args=a.parse_args()
    out=args.output.resolve();require(ROOT not in out.parents and out!=ROOT,"external evidence required");out.mkdir(parents=True,exist_ok=True)
    profiles=[(1920,1080),(1536,900),(1500,900),(1440,900),(768,1024),(390,844),(320,900)] if args.engine=="chromium" else [(1920,1080),(1536,900),(768,1024),(390,844)]
    rows=[]
    with http.server.ThreadingHTTPServer(("127.0.0.1",0),functools.partial(Handler,directory=str(ROOT))) as server:
        threading.Thread(target=server.serve_forever,daemon=True).start()
        origin="http://127.0.0.1:"+str(server.server_port)
        try:
            with sync_playwright() as pw:
                browser=getattr(pw,args.engine).launch(headless=True)
                for w,h in profiles:
                    for theme in ("dark","light"):
                        try:row=case(browser,origin,w,h,theme,out)
                        except Exception as e:row={"viewport":[w,h],"theme":theme,"pass":False,"error":str(e)}
                        rows.append(row);print("R51P1_CASE "+json.dumps({k:v for k,v in row.items() if k!="geometry"}),flush=True)
                        (out/"geometry.json").write_text(json.dumps(rows,indent=2))
                browser.close()
        finally:server.shutdown()
    passed=sum(r["pass"] for r in rows)
    print("R51P1_RESULT "+json.dumps({"engine":args.engine,"passed":passed,"expected":len(profiles)*2}),flush=True)
    require(passed==len(profiles)*2,"pricing geometry qualification failed")
if __name__=="__main__":main()

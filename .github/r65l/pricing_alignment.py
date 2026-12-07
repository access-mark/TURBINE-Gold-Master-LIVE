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
        require(cards[-1]["hrefs"]==["founding-500.html?tier=4999#f500-offer","enterprise.html"],"enterprise route lost")
        pack_data=p.evaluate("""()=>{
          const grid=document.querySelector('#capacity-packs .three');
          const rect=e=>{const r=e.getBoundingClientRect();return {left:r.left,right:r.right,top:r.top,bottom:r.bottom,width:r.width,height:r.height}};
          const amountStyle=e=>{const s=getComputedStyle(e);return {size:parseFloat(s.fontSize),weight:s.fontWeight,lineHeight:s.lineHeight}};
          return {grid:rect(grid),base:amountStyle(document.querySelector('#sole-proprietor-plan .price-figure strong')),
            cards:[...grid.children].map(c=>({box:rect(c),eyebrow:rect(c.querySelector('.eyebrow')),heading:rect(c.querySelector('h3')),description:rect(c.querySelector(':scope > p')),
              options:[...c.querySelectorAll('.capacity-pack-option')].map(o=>{
                const h=o.querySelector('h4'),a=o.querySelector('.capacity-pack-price strong'),u=o.querySelector('.capacity-pack-price span'),l=o.querySelector('.value-checks');
                return {box:rect(o),heading:rect(h),amount:rect(a),unit:rect(u),allowances:rect(l),name:h.textContent,price:a.textContent,vat:u.textContent,font:amountStyle(a),titleSize:parseFloat(getComputedStyle(h).fontSize),visible:getComputedStyle(a).visibility==='visible'&&getComputedStyle(u).visibility==='visible'};
              })}))};
        }""")
        pack_cards=pack_data["cards"]
        require(len(pack_cards)==3 and all(len(c["options"])==3 for c in pack_cards),"capacity card inventory")
        expected=[["Storage Mini","R199"],["Storage Standard","R699"],["Storage Large","R2,499"],["Compute Mini","R299"],["Compute Standard","R999"],["Compute Large","R3,499"],["Scale Mini","R449"],["Scale Standard","R1,499"],["Scale Large","R4,999"]]
        require([[o["name"],o["price"]] for c in pack_cards for o in c["options"]]==expected,"capacity prices changed")
        pack_rows=[]
        for c in pack_cards:
            if not pack_rows or not near(c["box"]["top"],pack_rows[-1][0]["box"]["top"]):pack_rows.append([c])
            else:pack_rows[-1].append(c)
        require([len(r) for r in pack_rows]==([3] if w>850 else [2,1] if w>570 else [1,1,1]),"capacity responsive arrangement")
        for row in pack_rows:
            reference=row[0]
            for c in row:
                require(near(c["box"]["height"],reference["box"]["height"]),"unequal capacity card heights")
                for key in ("eyebrow","heading","description"):
                    require(near(c[key]["top"],reference[key]["top"]),"capacity card header alignment: "+key)
                ordered=[c[key] for key in ("eyebrow","heading","description")]
                for i,o in enumerate(c["options"]):
                    target=reference["options"][i]
                    require(o["vat"]=="/ month · excl. VAT" and o["visible"],"capacity price/VAT not visible")
                    require(o["font"]==pack_data["base"] and o["font"]["size"]>=2*o["titleSize"]-.1,"capacity price typography differs from base plan")
                    for key in ("box","heading","amount","unit","allowances"):
                        require(near(o[key]["top"],target[key]["top"]),"capacity Mini/Standard/Large alignment: "+o["name"]+" "+key)
                    ordered.extend(o[key] for key in ("heading","amount","unit","allowances"))
                for first,second in zip(ordered,ordered[1:]):
                    require(first["bottom"]<=second["top"]+1,"capacity rows overlap")
                for r in ordered:
                    require(r["left"]>=c["box"]["left"]-1 and r["right"]<=c["box"]["right"]+1 and r["top"]>=c["box"]["top"]-1 and r["bottom"]<=c["box"]["bottom"]+1,"capacity content overflow")
        data["capacityGeometry"]=pack_data
        require(not unexpected and not errors,"unexpected browser requests or errors: "+str((unexpected,errors)))
        if w in (1920,1536,390):
            p.locator(".price-segment-grid").screenshot(path=str(out/f"pricing-{w}-{theme}.png"),animations="disabled",timeout=20000)
            p.locator("#capacity-packs .three").screenshot(path=str(out/f"capacity-prices-{w}-{theme}.png"),animations="disabled",timeout=20000)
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
                        rows.append(row);print("R56_GEOMETRY_CASE "+json.dumps({k:v for k,v in row.items() if k!="geometry"}),flush=True)
                        (out/"geometry.json").write_text(json.dumps(rows,indent=2))
                browser.close()
        finally:server.shutdown()
    passed=sum(r["pass"] for r in rows)
    print("R56_GEOMETRY_RESULT "+json.dumps({"engine":args.engine,"passed":passed,"expected":len(profiles)*2}),flush=True)
    require(passed==len(profiles)*2,"pricing geometry qualification failed")
if __name__=="__main__":main()

"""R64: three-engine responsive artwork, geometry and accessibility qualification."""
import argparse, functools, http.server, importlib.util, json, threading, subprocess
from pathlib import Path
from playwright.sync_api import sync_playwright, expect
ROOT=Path(__file__).resolve().parents[2]
spec=importlib.util.spec_from_file_location("qa",ROOT/".github/r46/experience_qualification.py")
qa=importlib.util.module_from_spec(spec);spec.loader.exec_module(qa)
PROFILES={"desktop":(1920,1080),"tablet":(768,1024),"mobile":(390,844),"reflow":(320,900)}
PAGES=json.loads((ROOT/".github/r64/asset-manifest.json").read_text())["pages"]
DELIVERY={e["path"]:e for e in json.loads((ROOT/".github/r65c/ARTWORK_DELIVERY.json").read_text())["entries"]}
def require(ok,msg):
    if not ok:raise AssertionError(msg)
# Capture authored/runtime loading policy before the screenshot harness intentionally
# forces all images to decode. The settle logic is identical to qa.ready.
def settle_render(page):
    return page.evaluate("""async()=>{
      for(const i of document.images)i.loading='eager';
      await Promise.all(Array.from(document.images).map(i=>i.decode().catch(()=>{})));
      await document.fonts.ready;
      const key=()=>JSON.stringify([document.documentElement.scrollWidth,document.documentElement.scrollHeight,...Array.from(document.querySelectorAll('.header,.head-inner,main,.trial-launch')).map(e=>{const r=e.getBoundingClientRect();return [r.x,r.y,r.width,r.height]})]);
      let last='',same=0;
      for(let i=0;i<30;i++){await new Promise(r=>setTimeout(r,70));const now=key();if(now===last)same++;else same=0;last=now;if(same>=3)return true;}
      return false;
    }""")

def case(browser,origin,entry,profile,theme,out,axe):
    w,h=PROFILES[profile]
    c,errors,blocked,bad,font=qa.make_context(browser,origin,w,h,theme)
    p=c.new_page();row={"page":entry["page"],"profile":profile,"theme":theme,"pass":False}
    try:
        response=p.goto(origin+"/"+entry["page"],wait_until="load",timeout=30000)
        require(response is not None and response.status==200,"navigation failure "+entry["page"])
        contextual=entry.get("placement",{}).get("mode")=="context"
        layout=p.locator("#r64-architecture-visual" if contextual else "#r64-architecture-hero");expect(layout).to_have_count(1)
        fig=layout.locator("figure[data-r64-artwork]");expect(fig).to_have_count(1)
        img=fig.locator("img");expect(img).to_be_visible()
        row["initialLoadingPolicy"]={"loading":img.get_attribute("loading"),"fetchpriority":img.get_attribute("fetchpriority")}
        if contextual:
            expect(img).to_have_attribute("loading","lazy")
            expect(img).to_have_attribute("fetchpriority","low")
        elif entry["page"] in DELIVERY:
            expect(img).to_have_attribute("loading","lazy")
            expect(img).to_have_attribute("fetchpriority","low")
            pre=p.locator('link[rel="preload"][as="image"][media="(min-width: 1121px)"]')
            expect(pre).to_have_count(1)
            expect(pre).to_have_attribute("fetchpriority","high")
            expect(pre).to_have_attribute("imagesizes","45vw")
            require(pre.get_attribute("imagesrcset")==img.get_attribute("srcset"),"preload and responsive source mismatch")
            require(pre.evaluate("e=>matchMedia(e.media).matches")== (w>=1121),"desktop preload must not match stacked layout")
            expect(img).to_have_attribute("sizes","(max-width: 1120px) 92vw, 45vw")
            row["preloadMatchesViewport"]=w>=1121
        else:
            expect(img).to_have_attribute("loading","eager")
        require(settle_render(p),"unstable page")
        img.scroll_into_view_if_needed()
        img.evaluate("async img=>{await img.decode();await document.fonts.ready}")
        link=fig.locator("a");expect(link).to_have_attribute("href",entry["assets"][0]["path"])
        expect(link).to_have_attribute("target","_blank")
        expect(fig.locator("figcaption")).to_contain_text("Click to enlarge")
        expect(p.locator('meta[name="robots"]')).to_have_attribute("content","noindex, follow")
        geo=layout.evaluate("""s=>{
          const contextual=s.id==='r64-architecture-visual',fig=s.querySelector('figure[data-r64-artwork]'),img=fig.querySelector('img'),wrap=s.closest('.wrap');
          const pageHero=document.querySelector('main .page-hero');
          const r=e=>e.getBoundingClientRect(),b=r(fig),i=r(img),w=r(wrap),f=r(fig.querySelector('figcaption')),g=r(s);
          const previous=contextual?s.previousElementSibling:null;
          const copy=contextual?pageHero:s.children[0];
          const a=r(copy),expectedGap=contextual?parseFloat(getComputedStyle(s).marginBlockStart):16;
          const separation=contextual?(previous?g.top-r(previous).bottom:-1):Math.max(b.left-a.right,b.top-a.bottom);
          return {viewport:innerWidth,docWidth:document.documentElement.scrollWidth,
            theme:document.documentElement.dataset.theme||'dark',
            contextual,contained:[b,i,f,g].every(x=>x.left>=w.left-1&&x.right<=w.right+1)&&i.left>=g.left-1&&i.right<=g.right+1,
            separation,expectedGap,imageWidth:i.width,imageHeight:i.height,decoded:img.complete&&img.naturalWidth>0,
            src:new URL(img.currentSrc).pathname.slice(1),alt:img.alt,
            h1:copy.querySelectorAll('h1').length,actions:copy.querySelectorAll('.cta-row a').length,
            captionGap:f.top-i.bottom};
        }""")
        row["geometry"]=geo
        require(geo["docWidth"]<=w+1 and geo["contained"] and geo["theme"]==theme,"overflow or theme "+json.dumps(geo))
        require(geo["separation"]>=max(13.5,geo["expectedGap"]-1) and (contextual or geo["separation"]>=16) and geo["captionGap"]>=-1,"hero overlap or insufficient spacing "+json.dumps(geo))
        require(geo["decoded"] and geo["imageWidth"]>=240 and abs(geo["imageWidth"]/geo["imageHeight"]-1600/900)<.035,"artwork dimensions or decode "+json.dumps(geo))
        require(geo["src"] in {a["path"] for a in entry["assets"]} and len(geo["alt"])>=70,"image source or accessibility "+json.dumps(geo))
        require(geo["h1"]==1 and geo["actions"]>=1,"original hero route missing")
        metrics=p.evaluate(qa.METRICS)
        require(metrics["loadedDMFaces"]>0 and not metrics["brokenVisibleImages"],"font or image regression")
        scan=qa.axe_scan(p,axe)
        row["axe"]=scan
        if entry["page"]=="enterprise.html":
            # Preserve the original artwork-scroll axe scan; collect viewport evidence
            # before any interaction changes the scroll position.
            model=p.locator('section[aria-labelledby="enterprise-model-heading"]')
            links=model.locator(".three > article > a")
            expect(links).to_have_count(3)
            row["artworkScrollTargets"]=links.evaluate_all("""nodes=>{
              const rect=e=>{const r=e.getBoundingClientRect();return {left:r.left,top:r.top,right:r.right,bottom:r.bottom,width:r.width,height:r.height}};
              const header=document.querySelector('.header'),launcher=document.querySelector('.trial-launch');
              return {scrollY:scrollY,viewport:[innerWidth,innerHeight],header:header?rect(header):null,launcher:launcher?rect(launcher):null,targets:nodes.map(e=>({href:e.getAttribute('href'),rect:rect(e)}))};
            }""")
            p.screenshot(path=str(out/("enterprise-"+profile+"-"+theme+"-artwork-scroll-viewport.png")),animations="disabled",timeout=30000)
            row["operatingModelTargets"]=[]
            for index,href in enumerate(("sales-and-crm.html","product-stack.html#run","business-intelligence.html")):
                target=links.nth(index)
                expect(target).to_have_attribute("href",href)
                expect(target).to_have_class("btn ghost")
                target.evaluate("e=>e.scrollIntoView({block:'center',inline:'nearest',behavior:'instant'})")
                target.click(trial=True,timeout=10000)
                size=target.evaluate("""e=>{
                  const r=e.getBoundingClientRect(),x=r.x+r.width/2,y=r.y+r.height/2;
                  const hits=[-12,0,12].every(dx=>[-12,0,12].every(dy=>{const n=document.elementFromPoint(x+dx,y+dy);return n===e||e.contains(n)}));
                  return {href:e.getAttribute('href'),width:r.width,height:r.height,center24pxHitArea:hits,scrollY:scrollY};
                }""")
                row["operatingModelTargets"].append(size)
                require(size["width"]>=44 and size["height"]>=44 and size["center24pxHitArea"],"enterprise operating-model CTA hit area "+json.dumps(size))
        require(not scan["violations"],"axe "+json.dumps(scan["violations"]))
        layout.screenshot(path=str(out/(entry["page"][:-5]+"-"+profile+"-"+theme+".png")),animations="disabled",timeout=30000)
        require(not(errors or blocked or bad or font),"browser/request issues "+str((errors,blocked,bad,font)))
        row["pass"]=True
    except Exception as e:row["error"]=str(e)
    finally:c.close()
    return row
def main():
    p=argparse.ArgumentParser();p.add_argument("--engine",required=True,choices=("chromium","firefox","webkit"));p.add_argument("--axe",required=True,type=Path);p.add_argument("--output",required=True,type=Path);args=p.parse_args()
    out=args.output.resolve();require(out!=ROOT and ROOT not in out.parents,"external evidence required");out.mkdir(parents=True,exist_ok=True)
    rows=[]
    with http.server.ThreadingHTTPServer(("127.0.0.1",0),functools.partial(qa.Handler,directory=str(ROOT))) as server:
        threading.Thread(target=server.serve_forever,daemon=True).start()
        origin="http://127.0.0.1:"+str(server.server_port)
        try:
            with sync_playwright() as pw:
                browser=getattr(pw,args.engine).launch(headless=True)
                for entry in PAGES:
                    for profile in PROFILES:
                        for theme in ("dark","light"):
                            row=case(browser,origin,entry,profile,theme,out,args.axe)
                            rows.append(row);print("R64_ARTWORK_CASE "+json.dumps(row,ensure_ascii=True),flush=True)
                            (out/"cases.json").write_text(json.dumps(rows,indent=2,ensure_ascii=True))
                browser.close()
        finally:server.shutdown()
    report={"source":subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT,text=True).strip(),"engine":args.engine,"expected":len(PAGES)*len(PROFILES)*2,"passed":sum(x["pass"] for x in rows),"scope":"Conceptual artwork responsive geometry and automated accessibility; founder visual acceptance remains separate."}
    print("R64_ARTWORK_RESULT "+json.dumps(report),flush=True)
    require(report["expected"]==56 and report["passed"]==56,"artwork qualification incomplete")
if __name__=="__main__":main()

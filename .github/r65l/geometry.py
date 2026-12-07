"""Read-only measured padding, alignment, geometry and automated accessibility audit."""
import argparse,collections,functools,http.server,importlib.util,json,threading,subprocess
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[2]
M=json.loads((ROOT/".github/r65l/MANIFEST.json").read_text())
spec=importlib.util.spec_from_file_location("qa",ROOT/".github/r58/experience.py")
qa=importlib.util.module_from_spec(spec);spec.loader.exec_module(qa)
PRIORITY=tuple(sorted(set(qa.REPRESENTATIVE)|{"product-stack.html","trade-partnerships.html","why-turbine.html","journeys.html","roles/accountant.html","capabilities.html","business-types.html","marketing.html","migration.html","adoption.html"}))
PROFILES=((320,900),(390,844),(768,1024),(1120,900),(1121,900),(1920,1080),(3440,1440),(3840,2160))
GEOM="""criteria=>{
 const visible=e=>{const r=e.getBoundingClientRect(),s=getComputedStyle(e);return r.width>0&&r.height>0&&e.getClientRects().length>0&&s.display!=='none'&&s.visibility!=='hidden'};
 const n=v=>Math.round(v*100)/100;
 const rect=e=>{const r=e.getBoundingClientRect();return {x:n(r.x),y:n(r.y+scrollY),w:n(r.width),h:n(r.height),right:n(r.right),bottom:n(r.bottom+scrollY)}};
 const box=e=>{const s=getComputedStyle(e);return {tag:e.tagName,id:e.id,cls:(e.getAttribute('class')||'').slice(0,180),heading:(e.querySelector('h1,h2,h3,h4')?.textContent||'').trim().slice(0,110),rect:rect(e),padding:[s.paddingTop,s.paddingRight,s.paddingBottom,s.paddingLeft],margin:[s.marginTop,s.marginRight,s.marginBottom,s.marginLeft],background:s.backgroundColor,borderTop:s.borderTopColor,shadow:s.boxShadow,gap:s.gap}};
 const children=e=>[...e.children].filter(x=>visible(x)&&!['absolute','fixed'].includes(getComputedStyle(x).position));
 const gaps=e=>{const a=children(e);return a.slice(1).map((x,i)=>({from:a[i].tagName,to:x.tagName,fromClass:a[i].className,toClass:x.className,gap:n(rect(x).y-rect(a[i]).bottom)}))};
 const sections=[...document.querySelectorAll('main > :is(section,.section,.page-hero,.content),main .article > section')].filter(visible).map(e=>{const b=box(e),a=children(e),r=b.rect;return {...b,contentTop:a.length?n(rect(a[0]).y-r.y):null,contentBottom:a.length?n(r.bottom-Math.max(...a.map(x=>rect(x).bottom))):null}});
 const cards=[...document.querySelectorAll('main .tile,main .price-plan,main .context-note,main .scale-note > div,main .business-stage-response,main .callout,main .screen,main .f500-panel,main .belief-card')].filter(visible).map(e=>({...box(e),childGaps:gaps(e)}));
 const flags=[];
 for(const e of document.querySelectorAll('main .tile')){
  if(!visible(e))continue;
  const a=e.firstElementChild;
  if(a?.matches('a:has(>img)')&&visible(a)){
   const gap=rect(a).y-rect(e).y,mt=parseFloat(getComputedStyle(a).marginTop);
   if(mt>=criteria.tileImageLeadingMarginPx)flags.push({kind:'leading-image-extra-margin',card:box(e),marginTop:mt,actualTopGap:n(gap)});
  }
  for(const p of e.querySelectorAll(':scope > p + p'))if(visible(p)&&visible(p.previousElementSibling)){
   const gap=rect(p).y-rect(p.previousElementSibling).bottom;
   if(gap<criteria.consecutiveParagraphGapPx)flags.push({kind:'consecutive-tile-paragraph-gap',card:box(e),actualGap:n(gap),text:p.textContent.trim().slice(0,110)});
  }
 }
 for(const e of document.querySelectorAll('main p.capability-small-note,main p.r5-preview,main p.value-note,main p.value-inline')){
  const prev=e.previousElementSibling;if(!prev||!visible(prev)||!visible(e)||!prev.matches('.three,.two,.gallery,.scale-note,.price-plans,.grid,.feature-strip,.pricing-grid,.price-grid,.tile'))continue;
  const gap=rect(e).y-rect(prev).bottom;
  if(gap<criteria.noteGapPx)flags.push({kind:'note-after-grid-gap',actualGap:n(gap),note:box(e),text:e.textContent.trim().slice(0,140)});
 }
 const pairs=[];
 if(innerWidth>1120)for(const e of document.querySelectorAll('main .hero-grid,main .split')){
  const a=children(e);if(!visible(e)||a.length!==2||!a.some(x=>x.matches('figure,.screen,.tile:has(img)')))continue;
  const r=a.map(rect);if(r[0].right>r[1].x+1&&r[1].right>r[0].x+1)continue;
  const delta=Math.abs(r[0].h-r[1].h),ratio=delta/Math.max(r[0].h,r[1].h);
  const row={layout:box(e),children:a.map(box),heightDifference:n(delta),ratio:n(ratio)};pairs.push(row);
  if(delta>criteria.pairedHeightImbalancePx&&ratio>criteria.pairedHeightImbalanceRatio)flags.push({kind:'paired-height-imbalance-review',...row});
 }
 const nestedWraps=[...document.querySelectorAll('main .wrap .wrap,main .article .wrap')].filter(visible).map(box);
 const c=children(document.querySelector('main'));
 return {sections,cards,pairs,nestedWraps,flags,majorBoundaries:c.map(box),headlineFont:[...document.querySelectorAll('main h1,main h2,main h3')].filter(visible).map(e=>({tag:e.tagName,text:e.textContent.trim().slice(0,100),size:getComputedStyle(e).fontSize,line:getComputedStyle(e).lineHeight,margin:getComputedStyle(e).margin}))};
}"""
def main():
    a=argparse.ArgumentParser();a.add_argument("--engine",choices=("chromium","firefox","webkit"),required=True);a.add_argument("--profile",choices=("390","1920","3440","priority","boundary"),required=True);a.add_argument("--axe",required=True,type=Path);a.add_argument("--output",type=Path,required=True);args=a.parse_args()
    out=args.output.resolve();out.mkdir(parents=True,exist_ok=True)
    pages=tuple(sorted(p.relative_to(ROOT).as_posix() for p in ROOT.rglob("*.html") if not any(x.startswith(".") for x in p.relative_to(ROOT).parts)))
    assert len(pages)==100 and set(PRIORITY)<=set(pages)
    if args.profile=="priority":profiles=PROFILES;paths=PRIORITY
    elif args.profile=="boundary":profiles=tuple(x for x in PROFILES if x[0] not in (390,1920,3440));paths=PRIORITY
    else:profiles=tuple(x for x in PROFILES if x[0]==int(args.profile));paths=pages
    expected=len(profiles)*len(paths)*2;rows=[]
    with http.server.ThreadingHTTPServer(("127.0.0.1",0),functools.partial(qa.Handler,directory=str(ROOT))) as server:
        threading.Thread(target=server.serve_forever,daemon=True).start();origin="http://127.0.0.1:"+str(server.server_port)
        try:
            with sync_playwright() as pw:
                browser=getattr(pw,args.engine).launch(headless=True)
                for w,h in profiles:
                    for theme in ("dark","light"):
                        for path in paths:
                            row={"page":path,"viewport":[w,h],"theme":theme,"issues":[]}
                            c,errors,blocked,bad,font=qa.make_context(browser,origin,w,h,theme)
                            p=c.new_page()
                            try:
                                stable=qa.ready(p,origin,path)
                                met=p.evaluate(qa.METRICS);row["metrics"]=met
                                geom=p.evaluate(GEOM,M["reviewCriteria"]);row["geometry"]=geom
                                if not stable:row["issues"].append("unstable layout")
                                if met["theme"]!=theme:row["issues"].append("theme mismatch")
                                if met["documentSize"][0]>w+1:row["issues"].append("horizontal overflow")
                                if met["brokenVisibleImages"]:row["issues"].append("broken visible images")
                                if not met["loadedDMFaces"]:row["issues"].append("font not proven loaded")
                                if args.profile in ("390","1920","3440") or (w,theme) in ((390,"dark"),(1920,"light")):
                                    ax=qa.axe_scan(p,args.axe);row["axe"]=ax
                                    if ax["violations"]:row["issues"].append("automated WCAG violations")
                                if path in PRIORITY and w in (390,1920,3440) and args.engine=="chromium":
                                    file=out/(path.replace("/","-").replace(".html","")+f"-{w}-{theme}.png")
                                    p.screenshot(path=str(file),full_page=True,animations="disabled",timeout=30000)
                                    row["screenshot"]=file.name
                                if errors or blocked or bad or font:row["issues"].append("browser or request errors")
                                row["requestEvidence"]={"errors":errors,"blocked":blocked,"http":bad,"fonts":font}
                            except Exception as e:row["issues"].append("audit exception: "+str(e))
                            finally:c.close()
                            rows.append(row)
                            print("WEB01_PAGE "+json.dumps({"page":path,"viewport":[w,h],"theme":theme,"issues":row["issues"],"reviewFlags":dict(collections.Counter(f["kind"] for f in row.get("geometry",{}).get("flags",[])))}),flush=True)
                browser.close()
        finally:server.shutdown()
    observations=[{"page":r["page"],"viewport":r["viewport"],"theme":r["theme"],**f} for r in rows for f in r.get("geometry",{}).get("flags",[])]
    bykind=collections.Counter(x["kind"] for x in observations)
    failures=[{"page":r["page"],"viewport":r["viewport"],"theme":r["theme"],"issues":r["issues"]} for r in rows if r["issues"]]
    report={"baseline":M["baseline"],"auditCommit":subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT,text=True).strip(),"engine":args.engine,"profile":args.profile,"expected":expected,"completed":len(rows),"measured":sum("geometry" in r for r in rows),"axeScans":sum("axe" in r for r in rows),"screenshots":sum("screenshot" in r for r in rows),"measuredSections":sum(len(r.get("geometry",{}).get("sections",[])) for r in rows),"measuredCards":sum(len(r.get("geometry",{}).get("cards",[])) for r in rows),"failures":failures,"reviewCounts":dict(bykind),"reviewExamples":{k:[x for x in observations if x["kind"]==k][:3] for k in bykind},"scope":"Computed browser geometry and sampled screenshots; padding and imbalance flags are editorial review observations, not a visual-certification assertion."}
    (out/"geometry-report.json").write_text(json.dumps({"report":report,"rows":rows,"reviewObservations":observations},indent=2,ensure_ascii=False),encoding="utf-8")
    print("WEB01_GEOMETRY_RESULT "+json.dumps(report,ensure_ascii=False),flush=True)
    if len(rows)!=expected or report["measured"]!=expected or failures:raise SystemExit(1)
    # Preserve the audit thresholds and require the three targeted spacing findings to close.
    unresolved={k:bykind[k] for k in ("leading-image-extra-margin","consecutive-tile-paragraph-gap","note-after-grid-gap") if bykind[k]}
    if unresolved:raise AssertionError("Unresolved measured spacing findings: "+str(unresolved))
if __name__=="__main__":main()

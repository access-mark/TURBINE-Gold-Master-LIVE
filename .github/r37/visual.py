"""R37 actual before/after browser evidence and typography/geometry contracts."""
import argparse,importlib.util,json,subprocess,tarfile,tempfile
from pathlib import Path
from contextlib import ExitStack
from hashlib import sha256
from playwright.sync_api import sync_playwright,expect
ROOT=Path(__file__).resolve().parents[2]
BASE="57ee4212ca03b31ba7472ce440fdd0c74e21030d"
spec=importlib.util.spec_from_file_location("r27",ROOT/".github/r27/visual_parity.py")
v=importlib.util.module_from_spec(spec);spec.loader.exec_module(v)
PAGES=("index.html","founding-500.html")
PROFILES={"desktop":(1920,1080),"tablet":(768,1024),"mobile":(390,844),"reflow":(320,900)}
INSPECT="""()=>{const h=document.querySelector('.f500-exec-hero'),a=h?.querySelector('.f500-actions'),n=h?.querySelector('.f500-registration-hero-note'),q=s=>document.querySelector(s),r=e=>{const b=e.getBoundingClientRect();return [b.x,b.y,b.width,b.height,b.bottom]},style=e=>{const s=getComputedStyle(e);return {font:s.fontFamily,size:s.fontSize,weight:s.fontWeight,line:s.lineHeight,color:s.color,background:s.backgroundColor,boxShadow:s.boxShadow,textShadow:s.textShadow}},button=e=>({text:e.textContent,href:e.getAttribute('href'),size:r(e).slice(2,4)}),seen=e=>e.getBoundingClientRect().width>0&&e.getBoundingClientRect().height>0&&getComputedStyle(e).visibility!=='hidden';const samples={};for(const [name,selector] of [['note','.f500-registration-hero-note'],['headline','.f500-headline'],['tagline','.f500-tagline'],['accent','.f500-product-em'],['product','.f500-exec-product'],['emblem','.f500-exec-emblem'],['wave','.f500-exec-wave'],['fact','.f500-exec-facts strong'],['screen','figure.screen'],['registration','.f500-reg-panel'],['quote','.f500-quote']]){const e=q(selector);if(e)samples[name]=e}return {gap:n?n.getBoundingClientRect().top-a.getBoundingClientRect().bottom:null,margin:n?getComputedStyle(n).marginTop:null,buttons:a?[...a.querySelectorAll('a')].map(button):[],noteText:n?.textContent??null,noteLinks:n?[...n.querySelectorAll('a')].map(button):[],samples:Object.fromEntries(Object.entries(samples).map(([k,e])=>[k,{style:style(e),rect:r(e)}])),overflow:document.documentElement.scrollWidth-innerWidth,visibleImages:[...document.images].filter(seen).map(i=>({src:i.getAttribute('src'),selected:new URL(i.currentSrc||i.src).pathname,alt:i.alt,complete:i.complete&&i.naturalWidth>0})),noindex:document.querySelector('meta[name=robots]').content,fieldDisabled:document.querySelector('#f500-registration-fields')?.matches(':disabled')??null,formEmpty:document.querySelector('#f500-registration-form')?new FormData(document.querySelector('#f500-registration-form')).entries().next().done:null,links:[...document.querySelectorAll('a[href]')].map(e=>[e.getAttribute('href'),e.textContent]),screenCount:document.querySelectorAll('figure.screen').length}}"""
def capture(pw,engine,origin,path,w,h,theme,out,key,inputs,axe):
    browser=getattr(pw,engine).launch(headless=True);c=None
    try:
        c,errors,blocked,bad,font=v.qa.make_context(browser,origin,w,h,theme);seen={};font_issues=[]
        c.route(v.FONT_URL,inputs.handler(seen,font_issues))
        p=c.new_page();stable=v.qa.ready(p,origin,path)
        p.evaluate("async()=>{await document.fonts.ready;await new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))}")
        p.screenshot(animations="disabled");p.wait_for_timeout(250)
        metrics=p.evaluate(INSPECT);base_metrics=p.evaluate(v.qa.METRICS);layout=v.layout_hash(p)
        shot=p.screenshot(path=str(out/(key+"-viewport.png")),animations="disabled")
        p.wait_for_timeout(250);layout_stable=layout==v.layout_hash(p)
        if path in PAGES:
            p.locator(".f500-exec-hero").screenshot(path=str(out/(key+"-hero.png")),animations="disabled",timeout=30000)
            if path=="founding-500.html":
                p.locator("#f500-registration").screenshot(path=str(out/(key+"-registration.png")),animations="disabled",timeout=30000)
            else:
                p.locator("#r15-product-hero").screenshot(path=str(out/(key+"-product-section.png")),animations="disabled",timeout=30000)
        scan=v.qa.axe_scan(p,axe) if axe else None
        return {"metrics":metrics,"stable":stable and layout_stable,"layoutHash":layout,"screenshotSha256":sha256(shot).hexdigest(),"fontInputs":seen,"fontsLoaded":base_metrics["loadedDMFaces"],"issues":errors+blocked+bad+font+font_issues,"axe":scan}
    finally:
        if c is not None:c.close()
        browser.close()
def compare(b,c,path):
    issues=[];old,new=b["metrics"],c["metrics"]
    if path in PAGES:
        if abs(new["gap"]-12)>.5 or new["margin"]!="12px":issues.append(["CTA gap",old["gap"],new["gap"],new["margin"]])
    else:
        if b["layoutHash"]!=c["layoutHash"]:issues.append(["other-page geometry changed"])
        if old["screenCount"]==0 and b["screenshotSha256"]!=c["screenshotSha256"]:issues.append(["unaffected-page viewport changed"])
    if new["overflow"]>1 or new["overflow"]>max(old["overflow"],1):issues.append(["horizontal overflow",old["overflow"],new["overflow"]])
    for key in ("buttons","noteText","noteLinks","visibleImages","noindex","fieldDisabled","formEmpty","links","screenCount"):
        if old[key]!=new[key]:issues.append(["changed protected state",key])
    if any(not i["complete"] for i in new["visibleImages"]):issues.append(["broken visible image"])
    if new["noindex"]!="noindex, follow":issues.append(["indexing hold"])
    if path=="founding-500.html" and not(new["fieldDisabled"] and new["formEmpty"]):issues.append(["registration hold"])
    if set(old["samples"])!=set(new["samples"]):issues.append(["sample inventory"])
    for name,after in new["samples"].items():
        before=old["samples"][name]
        for key in ("font","size","weight","line","color","background"):
            if before["style"][key]!=after["style"][key]:issues.append(["typography or color changed",name,key,before["style"][key],after["style"][key]])
        if any(abs(x-y)>.5 for x,y in zip(before["rect"][2:4],after["rect"][2:4])):issues.append(["element dimensions changed",name])
        if name in {"product","emblem","wave","screen","registration","quote"} and before["style"]["boxShadow"]==after["style"]["boxShadow"]:issues.append(["shadow not applied",name])
        if name in {"accent","tagline","fact"} and before["style"]["textShadow"]==after["style"]["textShadow"]:issues.append(["text depth not applied",name])
    if not(b["stable"] and c["stable"] and b["fontsLoaded"]>0 and c["fontsLoaded"]>0 and b["fontInputs"] and b["fontInputs"]==c["fontInputs"]):issues.append(["font or layout stability"])
    if b["issues"] or c["issues"]:issues.append(["browser/network issues",b["issues"],c["issues"]])
    if c["axe"] and c["axe"]["violations"]:issues.append(["axe violations",c["axe"]["violations"]])
    return issues
def main():
    a=argparse.ArgumentParser();a.add_argument("--engine",choices=("chromium","firefox","webkit"),required=True);a.add_argument("--output",type=Path,required=True);a.add_argument("--axe",type=Path,required=True);args=a.parse_args()
    out=args.output.resolve();out.mkdir(parents=True,exist_ok=True);v.lab.require(out!=ROOT and ROOT not in out.parents,"evidence outside source")
    profiles=list(PROFILES) if args.engine=="chromium" else ["desktop","mobile"];cases=[(p,profile,theme) for profile in profiles for p in PAGES for theme in ("dark","light")]
    if args.engine=="chromium":cases += [(p,profile,t) for p in ("pricing.html","experience.html","why-turbine.html") for profile in ("desktop","mobile") for t in ("dark","light")]
    rows=[]
    with tempfile.TemporaryDirectory(prefix="r37-") as td,ExitStack() as stack:
        stage=Path(td)/"baseline";stage.mkdir();archive=Path(td)/"baseline.tar"
        with archive.open("wb") as f:subprocess.run(["git","archive",BASE],cwd=ROOT,stdout=f,check=True)
        with tarfile.open(archive) as tar:tar.extractall(stage,filter="data")
        old=v.lab.start_server(stack,stage);new=v.lab.start_server(stack,ROOT)
        with sync_playwright() as pw:
            for path,profile,theme in cases:
                w,h=PROFILES[profile];key=path[:-5]+"-"+profile+"-"+theme;inputs=v.FontInputs()
                try:
                    b=capture(pw,args.engine,old,path,w,h,theme,out,key+"-before",inputs,None);inputs.locked=True
                    c=capture(pw,args.engine,new,path,w,h,theme,out,key+"-after",inputs,args.axe)
                    issues=compare(b,c,path)
                    row={"page":path,"profile":profile,"theme":theme,"before":b,"after":c,"issues":issues,"pass":not issues}
                except Exception as e:row={"page":path,"profile":profile,"theme":theme,"issues":[str(e)],"pass":False}
                rows.append(row);print("R37_PAIR "+json.dumps({"page":path,"profile":profile,"theme":theme,"gapBefore":row.get("before",{}).get("metrics",{}).get("gap"),"gapAfter":row.get("after",{}).get("metrics",{}).get("gap"),"issues":row["issues"],"pass":row["pass"]}),flush=True)
    report={"engine":args.engine,"source":subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT,text=True).strip(),"expected":len(cases),"passed":sum(x["pass"] for x in rows),"rows":rows,"scope":"Rendered automated comparison; manual before/after visual approval and physical device acceptance remain separate."}
    (out/"visual-review.json").write_text(json.dumps(report,indent=2)+"\n");print("R37_VISUAL_RESULT "+json.dumps({k:x for k,x in report.items() if k!="rows"}),flush=True)
    if report["passed"]!=len(cases):raise SystemExit(1)
if __name__=="__main__":main()

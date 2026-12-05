"""R39 focused registration spacing, exact surrounding style and closed-form evidence."""
import argparse,importlib.util,json,subprocess,tarfile,tempfile
from pathlib import Path
from contextlib import ExitStack
from hashlib import sha256
from playwright.sync_api import sync_playwright,expect
ROOT=Path(__file__).resolve().parents[2]
BASE="5d7826a8af71f2f3ae17843cef69dbe719bd90f2"
spec=importlib.util.spec_from_file_location("v",ROOT/".github/r27/visual_parity.py")
v=importlib.util.module_from_spec(spec);spec.loader.exec_module(v)
PROFILES={"desktop":(1920,1080),"tablet":(768,1024),"mobile":(390,844),"reflow":(320,900)}
INSPECT="""()=>{const $=s=>document.querySelector(s),panel=$('.f500-reg-panel'),b=$('#f500-reg-submit'),n=$('#f500-registration-status'),f=$('.f500-reg-footnote'),r=e=>{const q=e.getBoundingClientRect();return [q.x,q.y,q.width,q.height,q.bottom]},style=e=>{const s=getComputedStyle(e);return [s.fontFamily,s.fontSize,s.fontWeight,s.lineHeight,s.color,s.backgroundColor,s.backgroundImage,s.boxShadow,s.border,s.padding,s.borderRadius,s.display]},controls=[...panel.querySelectorAll('input,select,button')].map(e=>({id:e.id,disabled:e.matches(':disabled'),rect:r(e).slice(0,4),style:style(e)})),a=$('.f500-exec-hero .f500-actions'),h=$('.f500-exec-hero .f500-registration-hero-note');return {gapTop:r(n)[1]-r(b)[4],gapBottom:r(f)[1]-r(n)[4],margins:[getComputedStyle(n).marginTop,getComputedStyle(f).marginTop],heroGap:r(h)[1]-r(a)[4],boxes:[b,n,f].map(e=>({rect:r(e),style:style(e),text:e.textContent})),controls,formData:[...new FormData(b.form).entries()],fieldset:$('#f500-registration-fields').matches(':disabled'),overflow:document.documentElement.scrollWidth-innerWidth,links:[...document.querySelectorAll('a[href]')].map(e=>[e.getAttribute('href'),e.textContent]),robots:$('meta[name=robots]').content}}"""
def capture(pw,engine,origin,path,w,h,theme,out,key,inputs,axe):
    browser=getattr(pw,engine).launch(headless=True);c=None
    try:
        c,errors,blocked,bad,font=v.qa.make_context(browser,origin,w,h,theme)
        seen={};font_issues=[];c.route(v.FONT_URL,inputs.handler(seen,font_issues));p=c.new_page()
        stable=v.qa.ready(p,origin,path)
        p.evaluate("async()=>{await document.fonts.ready;await new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))}")
        p.screenshot(animations="disabled");p.wait_for_timeout(250)
        m=p.evaluate(INSPECT) if path=="founding-500.html" else None
        metrics=p.evaluate(v.qa.METRICS);layout=v.layout_hash(p)
        img=p.screenshot(path=str(out/(key+"-viewport.png")),animations="disabled")
        p.wait_for_timeout(250);repeat=p.screenshot(animations="disabled")
        layout_stable=layout==v.layout_hash(p)
        if path=="founding-500.html":
            p.locator(".f500-reg-panel").screenshot(path=str(out/(key+"-registration.png")),animations="disabled",timeout=30000)
        scan=v.qa.axe_scan(p,axe) if axe else None
        return {"metrics":m,"stable":stable and layout_stable and img==repeat,"layout":layout,"screenshot":sha256(img).hexdigest(),"fontInputs":seen,"fontsLoaded":metrics["loadedDMFaces"],"issues":errors+blocked+bad+font+font_issues,"axe":scan,"overflow":metrics["documentSize"][0]-w}
    finally:
        if c is not None:c.close()
        browser.close()
def compare(b,c,path):
    issues=[]
    if not(b["stable"] and c["stable"] and b["fontsLoaded"]>0 and c["fontsLoaded"]>0 and b["fontInputs"] and b["fontInputs"]==c["fontInputs"]):issues.append("font or screenshot stability")
    if b["issues"] or c["issues"]:issues.append(["browser issues",b["issues"],c["issues"]])
    if c["overflow"]>1:issues.append("horizontal overflow")
    if c["axe"] and c["axe"]["violations"]:issues.append(["axe violations",c["axe"]["violations"]])
    if path=="index.html":
        if b["layout"]!=c["layout"] or b["screenshot"]!=c["screenshot"]:issues.append("unaffected home parity")
        return issues
    old,new=b["metrics"],c["metrics"]
    if abs(new["gapTop"]-12)>.5 or abs(new["gapBottom"]-12)>.5 or new["margins"]!=["12px","12px"]:issues.append(["registration spacing",new["gapTop"],new["gapBottom"],new["margins"]])
    if abs(new["heroGap"]-12)>.5:issues.append("prior CTA spacing regression")
    for k in ("controls","formData","fieldset","links","robots"):
        if old[k]!=new[k]:issues.append(["protected state changed",k])
    if not new["fieldset"] or new["formData"] or not all(x["disabled"] for x in new["controls"]) or new["robots"]!="noindex, follow":issues.append("activation hold")
    for x,y in zip(old["boxes"],new["boxes"]):
        if x["style"]!=y["style"] or x["text"]!=y["text"] or any(abs(x["rect"][i]-y["rect"][i])>.5 for i in (0,2,3)):issues.append(["protected appearance changed",x,y])
    return issues
def main():
    a=argparse.ArgumentParser();a.add_argument("--engine",choices=("chromium","firefox","webkit"),required=True);a.add_argument("--output",type=Path,required=True);a.add_argument("--axe",type=Path,required=True);args=a.parse_args()
    out=args.output.resolve();out.mkdir(parents=True,exist_ok=True);v.lab.require(out!=ROOT and ROOT not in out.parents,"external evidence")
    profiles=list(PROFILES) if args.engine=="chromium" else ["desktop","mobile"]
    cases=[(path,profile,theme) for profile in profiles for path in ("founding-500.html","index.html") for theme in ("dark","light")]
    rows=[]
    with tempfile.TemporaryDirectory(prefix="r39-") as td,ExitStack() as stack:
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
                    issues=compare(b,c,path);row={"page":path,"profile":profile,"theme":theme,"before":b,"after":c,"issues":issues,"pass":not issues}
                except Exception as e:row={"page":path,"profile":profile,"theme":theme,"issues":[str(e)],"pass":False}
                rows.append(row);m=row.get("after",{}).get("metrics") or {};print("R39_PAIR "+json.dumps({"page":path,"profile":profile,"theme":theme,"top":m.get("gapTop"),"bottom":m.get("gapBottom"),"issues":row["issues"],"pass":row["pass"]}),flush=True)
    report={"engine":args.engine,"source":subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT,text=True).strip(),"expected":len(cases),"passed":sum(r["pass"] for r in rows),"spacingPairs":sum(r["pass"] and r["page"]=="founding-500.html" for r in rows),"rows":rows}
    (out/"review.json").write_text(json.dumps(report,indent=2)+"\n");print("R39_VISUAL_RESULT "+json.dumps({k:v for k,v in report.items() if k!="rows"}),flush=True)
    if report["passed"]!=len(cases):raise SystemExit(1)
if __name__=="__main__":main()

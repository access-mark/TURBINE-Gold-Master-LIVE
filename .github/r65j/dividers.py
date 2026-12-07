"""Computed chapter-divider verification with actual browser rendering."""
import argparse,functools,http.server,importlib.util,json,threading,subprocess
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[2]
spec=importlib.util.spec_from_file_location("qa",ROOT/".github/r46/experience_qualification.py")
qa=importlib.util.module_from_spec(spec);spec.loader.exec_module(qa)
m=json.loads((ROOT/".github/r65j/DIVIDERS.json").read_text())
PAGES=("index.html","founding-500.html","pricing.html","enterprise.html","product-stack.html","why-turbine.html","my-business.html","roles/accountant.html")
CHECK="""(selector)=>{
 const els=[...document.querySelectorAll(selector)];
 return {token:getComputedStyle(document.documentElement).getPropertyValue('--section-divider').trim(),
  boundaries:els.filter(e=>e.getBoundingClientRect().height>0).map(e=>{const s=getComputedStyle(e),r=e.getBoundingClientRect();
    return {id:e.id||e.className,shadow:s.boxShadow,top:s.borderTopColor,topWidth:s.borderTopWidth,left:r.left,right:r.right,width:r.width}}),
  nested: [...document.querySelectorAll('main details .section,main .tile,main .btn')].filter(e=>e.getBoundingClientRect().height>0).filter(e=>getComputedStyle(e).boxShadow.includes('168, 140, 92')||getComputedStyle(e).boxShadow.includes('163, 137, 97')).length};
}"""
def main():
    a=argparse.ArgumentParser();a.add_argument("--engine",required=True,choices=("chromium","firefox","webkit"));a.add_argument("--output",required=True,type=Path);args=a.parse_args()
    out=args.output.resolve();out.mkdir(parents=True,exist_ok=True);rows=[]
    with http.server.ThreadingHTTPServer(("127.0.0.1",0),functools.partial(qa.Handler,directory=str(ROOT))) as server:
        threading.Thread(target=server.serve_forever,daemon=True).start();origin="http://127.0.0.1:"+str(server.server_port)
        try:
            with sync_playwright() as pw:
                b=getattr(pw,args.engine).launch(headless=True)
                for w,h in ((390,844),(1920,1080),(3440,1440)):
                    for theme in ("dark","light"):
                        rgb="168, 140, 92" if theme=="dark" else "163, 137, 97"
                        for path in PAGES:
                            c,errors,blocked,bad,font=qa.make_context(b,origin,w,h,theme)
                            p=c.new_page();row={"page":path,"viewport":[w,h],"theme":theme,"pass":False}
                            try:
                                assert qa.ready(p,origin,path),"page readiness"
                                d=p.evaluate(CHECK,m["selector"]);row["computed"]=d
                                assert d["token"].lower()==m["colors"][theme],"theme divider token"
                                assert d["boundaries"],"no chapter boundaries"
                                assert d["nested"]==0,"divider leaked into nested controls"
                                for x in d["boundaries"]:
                                    assert rgb in x["shadow"] and "inset" in x["shadow"],"missing divider "+str(x)
                                    assert x["topWidth"]=="0px" or x["top"] in ("rgba(0, 0, 0, 0)","transparent"),"duplicate top border "+str(x)
                                    assert x["left"]>=-1 and x["right"]<=w+1,"horizontal overflow "+str(x)
                                if path=="index.html":
                                    p.screenshot(path=str(out/f"home-{w}-{theme}.png"),full_page=True,animations="disabled",timeout=30000)
                                assert not(errors or blocked or bad or font),"browser or request errors "+str((errors,blocked,bad,font))
                                row["pass"]=True
                            except Exception as e:row["error"]=str(e)
                            finally:c.close()
                            rows.append(row);print("R65J_DIVIDER_CASE "+json.dumps({k:v for k,v in row.items() if k!="computed"}),flush=True)
                b.close()
        finally:server.shutdown()
    report={"source":subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT,text=True).strip(),"engine":args.engine,"expected":48,"passed":sum(r["pass"] for r in rows),"boundaries":sum(len(r.get("computed",{}).get("boundaries",[])) for r in rows),"failures":[r for r in rows if not r["pass"]]}
    (out/"report.json").write_text(json.dumps({"report":report,"rows":rows},indent=2))
    print("R65J_DIVIDER_RESULT "+json.dumps(report),flush=True)
    assert report["passed"]==report["expected"],"divider qualification incomplete"
if __name__=="__main__":main()

"""R41 compare existing optimized baseline vs clean CSS candidate."""
import argparse,importlib.util,json,subprocess,tarfile,tempfile,statistics
from pathlib import Path
from contextlib import ExitStack
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[2]
BASE="0b03693a5db5b99c8b7e71606f6e460ced9f2cd5"
spec=importlib.util.spec_from_file_location("lab",ROOT/".github/r26/performance_lab.py")
lab=importlib.util.module_from_spec(spec);spec.loader.exec_module(lab)
PAGES=("index.html","founding-500.html","experience.html")
def main():
    a=argparse.ArgumentParser();a.add_argument("--profile",choices=lab.PROFILES,required=True);a.add_argument("--output",type=Path,required=True);args=a.parse_args()
    out=args.output.resolve();out.mkdir(parents=True,exist_ok=True);lab.require(out!=ROOT and ROOT not in out.parents,"evidence outside source")
    rows=[]
    with tempfile.TemporaryDirectory(prefix="r46-perf-") as td,ExitStack() as stack:
        stage=Path(td)/"baseline";stage.mkdir();archive=Path(td)/"baseline.tar"
        with archive.open("wb") as f:subprocess.run(["git","archive",BASE],cwd=ROOT,stdout=f,check=True)
        with tarfile.open(archive) as tar:tar.extractall(stage,filter="data")
        origins={"baseline":lab.start_server(stack,stage),"candidate":lab.start_server(stack,ROOT)}
        with sync_playwright() as pw:
            browser=pw.chromium.launch(headless=True)
            for p in PAGES:
                for theme in ("dark","light"):
                    for repeat in range(3):
                        for variant in (list(origins) if repeat%2==0 else list(reversed(origins))):
                            row={"page":p,"theme":theme,"repeat":repeat+1,"variant":variant}
                            try:row["metrics"]=lab.one(browser,origins[variant],p,lab.PROFILES[args.profile],theme)
                            except Exception as e:row["error"]=str(e)
                            rows.append(row);print("R46_LOAD "+json.dumps(row),flush=True)
            for page in ("enterprise.html","trade-partnerships.html"):
                for theme in ("dark","light"):
                    for repeat in range(3):
                        row={"page":page,"theme":theme,"repeat":repeat+1,"variant":"candidate"}
                        try:row["metrics"]=lab.one(browser,origins["candidate"],page,lab.PROFILES[args.profile],theme)
                        except Exception as e:row["error"]=str(e)
                        rows.append(row);print("R58_LOAD "+json.dumps(row),flush=True)
            browser.close()
    summary=[];issues=[]
    for p in PAGES:
        for theme in ("dark","light"):
            r={"page":p,"theme":theme}
            for v in ("baseline","candidate"):
                samples=[x["metrics"] for x in rows if x["page"]==p and x["theme"]==theme and x["variant"]==v and x.get("metrics",{}).get("valid")]
                r[v]={"valid":len(samples),"median":{k:round(statistics.median(x[k] for x in samples),3) if samples else None for k in ("lcpMs","fcpMs","cls","encodedNetworkBytes","observedLongTaskBlockingMs")}}
            b,c=r["baseline"],r["candidate"]
            if b["valid"]!=3 or c["valid"]!=3:issues.append([p,theme,"invalid sample"])
            else:
                x,y=b["median"],c["median"]
                if y["lcpMs"]>x["lcpMs"]+max(100,.10*x["lcpMs"]):issues.append([p,theme,"LCP regression",x["lcpMs"],y["lcpMs"]])
                if y["cls"]>.05 or y["cls"]>x["cls"]+.005:issues.append([p,theme,"CLS regression",x["cls"],y["cls"]])
                if args.profile=="mobile" and p in PAGES[:2] and y["lcpMs"]>=2000:issues.append([p,theme,"priority mobile LCP >=2000ms"])
            summary.append(r)
    for page in ("enterprise.html","trade-partnerships.html"):
        for theme in ("dark","light"):
            samples=[x["metrics"] for x in rows if x["page"]==page and x["theme"]==theme and x.get("metrics",{}).get("valid")]
            if len(samples)!=3:issues.append([page,theme,"invalid sample"])
            else:
                lcp=statistics.median(x["lcpMs"] for x in samples);cls=statistics.median(x["cls"] for x in samples)
                summary.append({"page":page,"theme":theme,"candidate":{"valid":3,"median":{"lcpMs":lcp,"cls":cls}},"scope":"new page, absolute thresholds, no invented baseline"})
                if cls>.05 or lcp>=2500:issues.append([page,theme,"absolute cold-load budget",lcp,cls])
    result={"source":subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT,text=True).strip(),"baseline":BASE,"profile":args.profile,"expected":48,"valid":sum(bool(x.get("metrics",{}).get("valid")) for x in rows),"summary":summary,"issues":issues,"scope":"3 samples per source/page/theme. Predeclared LCP noise allowance max(100ms,10%); median CLS <=0.05 and increase <=0.005. Not field performance."}
    (out/"performance.json").write_text(json.dumps({"result":result,"rows":rows},indent=2)+"\n");print("R58_PERFORMANCE_RESULT "+json.dumps(result),flush=True)
    if len(rows)!=result["expected"] or result["valid"]!=result["expected"] or issues:raise SystemExit(1)
if __name__=="__main__":main()

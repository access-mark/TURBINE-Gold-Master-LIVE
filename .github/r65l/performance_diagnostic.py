"""R65L-P2 diagnostic only: compare historical, deployed and candidate sources in the same browser and runner.
No historical or predecessor performance gate is replaced, relaxed or waived.
"""
import argparse,importlib.util,json,subprocess,tarfile,tempfile,statistics
from pathlib import Path
from contextlib import ExitStack
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[2]
spec=importlib.util.spec_from_file_location("historical",ROOT/".github/r64/performance.py")
perf=importlib.util.module_from_spec(spec);spec.loader.exec_module(perf)
lab=perf.lab
HISTORICAL=perf.BASE
DEPLOYED="1b66b09a6073631d38ab9c8d3dab7bbd8fab77c7"
PAGES=("command.html","about.html","product-stack.html")
REPEATS=3
VARIANTS=("historical","deployed","candidate")
def git(*args):return subprocess.check_output(["git",*args],cwd=ROOT,text=True).strip()
def unpack(ref,root,stage):
    archive=stage/(ref+".tar")
    with archive.open("wb") as stream:
        subprocess.run(["git","archive",ref],cwd=ROOT,stdout=stream,check=True)
    root.mkdir()
    with tarfile.open(archive) as tar:tar.extractall(root,filter="data")
def metrics(rows,page,theme,variant):
    selected=[x["metrics"] for x in rows if x["page"]==page and x["theme"]==theme and x["variant"]==variant and x.get("metrics",{}).get("valid")]
    keys=("lcpMs","fcpMs","cls","encodedNetworkBytes","observedLongTaskBlockingMs","fontCssDiscoveryMs","fontFileDiscoveryMs")
    return {"valid":len(selected),"median":{k:round(statistics.median([s[k] for s in selected if s.get(k) is not None]),3) if any(s.get(k) is not None for s in selected) else None for k in keys}}
def classify(b,c):
    if b["valid"]!=REPEATS or c["valid"]!=REPEATS:return ["invalid sample"]
    x,y=b["median"],c["median"];issues=[]
    if y["lcpMs"]>x["lcpMs"]+max(100,.10*x["lcpMs"]):issues.append(["LCP regression",x["lcpMs"],y["lcpMs"]])
    if y["cls"]>.05 or y["cls"]>x["cls"]+.005:issues.append(["CLS regression",x["cls"],y["cls"]])
    if y["cls"]>.05 or y["lcpMs"]>=2500:issues.append(["absolute cold-load budget",y["lcpMs"],y["cls"]])
    return issues
def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--profile",choices=lab.PROFILES,required=True);parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args();out=args.output.resolve()
    lab.require(out!=ROOT and ROOT not in out.parents,"evidence outside source");out.mkdir(parents=True,exist_ok=True)
    rows=[]
    with tempfile.TemporaryDirectory(prefix="r65l-p2-triple-") as td,ExitStack() as stack:
        stage=Path(td)
        unpack(HISTORICAL,stage/"historical",stage);unpack(DEPLOYED,stage/"deployed",stage)
        origins={"historical":lab.start_server(stack,stage/"historical"),"deployed":lab.start_server(stack,stage/"deployed"),"candidate":lab.start_server(stack,ROOT)}
        with sync_playwright() as pw:
            browser=pw.chromium.launch(headless=True)
            for page in PAGES:
                for theme in ("dark","light"):
                    for repeat in range(REPEATS):
                        order=VARIANTS[repeat:]+VARIANTS[:repeat]
                        for variant in order:
                            row={"page":page,"theme":theme,"repeat":repeat+1,"variant":variant}
                            try:row["metrics"]=lab.one(browser,origins[variant],page,lab.PROFILES[args.profile],theme)
                            except Exception as exc:row["error"]=str(exc)
                            rows.append(row);print("R65L_P2_DIAGNOSTIC_SAMPLE "+json.dumps(row),flush=True)
            browser.close()
    expected=len(PAGES)*2*REPEATS*len(VARIANTS)
    valid=sum(bool(r.get("metrics",{}).get("valid")) for r in rows)
    cases=[]
    for page in PAGES:
        for theme in ("dark","light"):
            summary={v:metrics(rows,page,theme,v) for v in VARIANTS}
            cases.append({"page":page,"theme":theme,"variants":summary,"historical_to_deployed":classify(summary["historical"],summary["deployed"]),"historical_to_candidate":classify(summary["historical"],summary["candidate"]),"deployed_to_candidate":classify(summary["deployed"],summary["candidate"])})
    result={"historical":HISTORICAL,"deployed":DEPLOYED,"candidate":git("rev-parse","HEAD"),"profile":args.profile,"expected":expected,"valid":valid,"cases":cases,"scope":"Diagnostic comparison with identical established lab instrumentation and performance thresholds; not a substitute for either full performance gate."}
    (out/"three-way-performance.json").write_text(json.dumps({"result":result,"rows":rows},indent=2)+"\n",encoding="utf-8")
    print("R65L_P2_DIAGNOSTIC_RESULT "+json.dumps(result),flush=True)
    # Diagnostics only: measurement completeness is mandatory; each comparison's
    # observed breaches are reported unchanged. Existing strict gates remain separate.
    lab.require(len(rows)==expected and valid==expected,"diagnostic measurement incomplete")
if __name__=="__main__":main()

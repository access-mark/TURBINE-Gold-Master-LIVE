"""R27P1: compare preload-only delivery with deployed R28 using existing cold-load instrumentation."""
import argparse
from contextlib import ExitStack
from pathlib import Path
import importlib.util
import json
import statistics
import subprocess
import tarfile
import tempfile
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[2]
BASE="79aa073de73838115a6453c9982aef2e983c896d"
spec=importlib.util.spec_from_file_location("r26lab",ROOT/".github/r26/performance_lab.py")
lab=importlib.util.module_from_spec(spec);spec.loader.exec_module(lab)
PAGES=("founding-500.html","pricing.html","experience.html")
THEMES=("dark","light")
VARIANTS=("baseline","preload-only")
METRICS=("lcpMs","fcpMs","cls","fontCssDiscoveryMs","fontFileDiscoveryMs","encodedNetworkBytes")
def main():
    a=argparse.ArgumentParser();a.add_argument("--profile",choices=lab.PROFILES,required=True);a.add_argument("--output",type=Path,required=True)
    args=a.parse_args();out=args.output.resolve();out.mkdir(parents=True,exist_ok=True)
    lab.require(out!=ROOT and ROOT not in out.parents,"evidence outside source")
    rows=[]
    with tempfile.TemporaryDirectory(prefix="r27p1-") as td,ExitStack() as stack:
        base=Path(td)/"baseline";base.mkdir()
        archive=Path(td)/"baseline.tar"
        with archive.open("wb") as f:subprocess.run(["git","archive",BASE],cwd=ROOT,stdout=f,check=True)
        with tarfile.open(archive) as tar:tar.extractall(base,filter="data")
        origins={"baseline":lab.start_server(stack,base),"preload-only":lab.start_server(stack,ROOT)}
        with sync_playwright() as pw:
            browser=pw.chromium.launch(headless=True)
            for page in PAGES:
                for theme in THEMES:
                    for repeat in range(3):
                        for variant in (VARIANTS if repeat%2==0 else VARIANTS[::-1]):
                            row={"page":page,"theme":theme,"variant":variant,"repeat":repeat+1}
                            try:row["metrics"]=lab.one(browser,origins[variant],page,lab.PROFILES[args.profile],theme)
                            except Exception as e:row["error"]=str(e)
                            rows.append(row);print("R27P1_LOAD "+json.dumps(row),flush=True)
            browser.close()
    comparisons=[]
    for page in PAGES:
        for theme in THEMES:
            row={"page":page,"theme":theme}
            for variant in VARIANTS:
                samples=[r["metrics"] for r in rows if r["page"]==page and r["theme"]==theme and r["variant"]==variant and r.get("metrics",{}).get("valid")]
                row[variant]={"valid":len(samples),"median":{k:round(statistics.median([m[k] for m in samples if m.get(k) is not None]),3) if any(m.get(k) is not None for m in samples) else None for k in METRICS}}
            comparisons.append(row)
    valid=sum(bool(r.get("metrics",{}).get("valid")) for r in rows)
    summary={"baseline":BASE,"source":subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT,text=True).strip(),"profile":args.profile,"expected":36,"observed":len(rows),"valid":valid,"comparisons":comparisons,"scope":"Laboratory samples; no field CWV or automatic promotion."}
    (out/"preload-performance.json").write_text(json.dumps({"summary":summary,"rows":rows},indent=2)+"\n")
    print("R27P1_PERFORMANCE "+json.dumps(summary),flush=True)
    if len(rows)!=36 or valid!=36:raise SystemExit(1)
if __name__=="__main__":main()

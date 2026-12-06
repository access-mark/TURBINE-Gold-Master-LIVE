"""Isolated comparative WebKit navigation diagnostic, no website change."""
import argparse, functools, http.server, importlib.util, json, subprocess, tarfile, tempfile, threading
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[2]
BASE="b40fcf05eef0ebe6e7ac53b975e68da1ebd51063"
CANDIDATE="a2091b938ae660569817cd1ea998f456ab327aa5"
def module(name,path):
    spec=importlib.util.spec_from_file_location(name,path)
    m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m
original=module("original",ROOT/".github/r63a/enterprise.py")
probe=module("probe",ROOT/".github/r65h-navdiag/probe.py")
def main():
    a=argparse.ArgumentParser();a.add_argument("--output",type=Path,required=True);a.add_argument("--axe",type=Path,required=True);args=a.parse_args()
    out=args.output.resolve();out.mkdir(parents=True,exist_ok=True)
    rows=[]
    with tempfile.TemporaryDirectory(prefix="r65h-navdiag-") as td, sync_playwright() as pw:
        browser=pw.webkit.launch(headless=True)
        for variant,sha in (("baseline",BASE),("candidate",CANDIDATE)):
            stage=Path(td)/variant;stage.mkdir()
            archive=Path(td)/(variant+".tar")
            with archive.open("wb") as f:subprocess.run(["git","archive",sha],cwd=ROOT,stdout=f,check=True)
            with tarfile.open(archive) as tar:tar.extractall(stage,filter="data")
            handler=functools.partial(original.qa.Handler,directory=str(stage))
            with http.server.ThreadingHTTPServer(("127.0.0.1",0),handler) as server:
                threading.Thread(target=server.serve_forever,daemon=True).start()
                origin="http://127.0.0.1:"+str(server.server_port)
                try:
                    for mode in ("original","observed_immediate","settled"):
                        impl=original if mode=="original" else probe
                        probe.DIAG_MODE=mode
                        for rep in (1,2):
                            dest=out/f"{variant}-{mode}-{rep}";dest.mkdir()
                            r=impl.run_case(browser,origin,"mobile","light",dest,args.axe)
                            row={"variant":variant,"sha":sha,"mode":mode,"repeat":rep,**r}
                            rows.append(row)
                            (out/"cases.json").write_text(json.dumps(rows,indent=2))
                            print("R65H_NAV_CASE "+json.dumps({**row,"issues":[s.split("\nAria snapshot:")[0] if isinstance(s,str) else s for s in row["issues"]]}),flush=True)
                finally:server.shutdown()
        browser.close()
    report={"expected":12,"completed":len(rows),"failed":[{"variant":r["variant"],"mode":r["mode"],"repeat":r["repeat"],"issues":[s.split("\nAria snapshot:")[0] if isinstance(s,str) else s for s in r["issues"]]} for r in rows if not r["pass"]],"settledCandidatePass":sum(r["variant"]=="candidate" and r["mode"]=="settled" and r["pass"] for r in rows)}
    print("R65H_NAV_RESULT "+json.dumps(report),flush=True)
    (out/"summary.json").write_text(json.dumps(report,indent=2))
    if len(rows)!=12 or report["failed"]:raise SystemExit(1)
if __name__=="__main__":main()

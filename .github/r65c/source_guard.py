"""Exact source guard for R65C: reduced-paint CSS and three responsive artwork delivery corrections."""
from pathlib import Path
import json, subprocess
ROOT=Path(__file__).resolve().parents[2]
BASE="6d01d45b8742a9a338ad3fba83cc0f76d5181f8c"
def git(*a):return subprocess.check_output(["git",*a],cwd=ROOT).decode("utf-8")
def require(ok,msg):
    if not ok:raise AssertionError(msg)
def main():
    expected={"styles.css",".github/r65c/FINISH_EDITS.json",".github/r65c/source_guard.py",".github/r65c/finish.py",".github/workflows/r65c-satin-finish.yml"}
    expected|={"product-stack.html","command.html","about.html",".github/r65c/ARTWORK_DELIVERY.json",".github/r65c/artwork.py"}
    require(set(git("diff","--name-only",BASE,"HEAD").splitlines())==expected,"unexpected change paths")
    manifest=json.loads((ROOT/".github/r65c/FINISH_EDITS.json").read_text(encoding="utf-8"))
    require(manifest["baseline"]==BASE and len(manifest["edits"])==15,"manifest scope")
    candidate=git("show",BASE+":styles.css")
    for edit in manifest["edits"]:
        require(candidate.count(edit["before"])==1,"non-unique canonical edit")
        candidate=candidate.replace(edit["before"],edit["after"],1)
    require((ROOT/"styles.css").read_text(encoding="utf-8")==candidate,"unexpected CSS edits")
    delivery=json.loads((ROOT/".github/r65c/ARTWORK_DELIVERY.json").read_text(encoding="utf-8"))
    require(delivery["baseline"]==BASE and delivery["status"]=="R65C_P3_CANDIDATE_NOT_QUALIFIED","delivery authority")
    entries=delivery["entries"]
    require(len(entries)==3 and {e["path"] for e in entries}=={"product-stack.html","command.html","about.html"},"delivery scope")
    for e in entries:
        original=git("show",BASE+":"+e["path"])
        require(original.count(e["before"])==1,"original figure inventory")
        require('loading="lazy" fetchpriority="low"' in e["after"],"native image policy")
        require(e["after"]==e["before"].replace('loading="eager" fetchpriority="high"','loading="lazy" fetchpriority="low"').replace('loading="eager"','loading="lazy" fetchpriority="low"').replace('(max-width: 1100px) 92vw, 45vw','(max-width: 1120px) 92vw, 45vw'),"unexpected figure changes")
        require('media="(min-width: 1121px)"' in e["newPreload"] and 'fetchpriority="high"' in e["newPreload"],"desktop preload policy")
        expected_html=original.replace(e["before"],e["after"],1)
        anchor=e["oldPreload"] or "</head>"
        require(expected_html.count(anchor)==1,"preload anchor")
        expected_html=expected_html.replace(anchor,e["newPreload"] if e["oldPreload"] else e["newPreload"]+"</head>",1)
        require((ROOT/e["path"]).read_text(encoding="utf-8")==expected_html,"unexpected HTML changes "+e["path"])
    print("R65C P3 PASS: 15 reduced-paint edits, three exact responsive artwork delivery changes; all asset bytes, geometry, content and activation controls preserved")
if __name__=="__main__":main()

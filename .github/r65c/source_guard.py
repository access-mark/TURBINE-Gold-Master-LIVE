"""Exact source guard for R65C: paint-only revision to canonical CSS."""
from pathlib import Path
import json, subprocess
ROOT=Path(__file__).resolve().parents[2]
BASE="6d01d45b8742a9a338ad3fba83cc0f76d5181f8c"
def git(*a):return subprocess.check_output(["git",*a],cwd=ROOT).decode("utf-8")
def require(ok,msg):
    if not ok:raise AssertionError(msg)
def main():
    expected={"styles.css",".github/r65c/FINISH_EDITS.json",".github/r65c/source_guard.py",".github/r65c/finish.py",".github/workflows/r65c-satin-finish.yml"}
    require(set(git("diff","--name-only",BASE,"HEAD").splitlines())==expected,"unexpected change paths")
    manifest=json.loads((ROOT/".github/r65c/FINISH_EDITS.json").read_text(encoding="utf-8"))
    require(manifest["baseline"]==BASE and len(manifest["edits"])==15,"manifest scope")
    candidate=git("show",BASE+":styles.css")
    for edit in manifest["edits"]:
        require(candidate.count(edit["before"])==1,"non-unique canonical edit")
        candidate=candidate.replace(edit["before"],edit["after"],1)
    require((ROOT/"styles.css").read_text(encoding="utf-8")==candidate,"unexpected CSS edits")
    print("R65C PASS: exact 15 canonical reduced-paint edits; all other public files and standard button geometry unchanged")
if __name__=="__main__":main()

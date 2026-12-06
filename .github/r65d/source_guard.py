"""R65D exact visual-only source guard."""
from pathlib import Path
import json, subprocess
ROOT=Path(__file__).resolve().parents[2]
BASE="2ea09a328654e715d85f06b5b63a294a0f558378"
def git(*a):return subprocess.check_output(["git",*a],cwd=ROOT).decode("utf-8")
def require(ok,msg):
    if not ok:raise AssertionError(msg)
def main():
    expected={"styles.css","founding-500.css",".github/r65d/FINISH_EDITS.json",".github/r65d/source_guard.py",".github/r65d/visual_compare.py",".github/workflows/r65d-blue-steel-depth.yml"}
    require(set(git("diff","--name-only",BASE,"HEAD").splitlines())==expected,"unexpected change paths")
    manifest=json.loads((ROOT/".github/r65d/FINISH_EDITS.json").read_text(encoding="utf-8"))
    require(manifest["baseline"]==BASE and manifest["status"]=="CANDIDATE_NOT_QUALIFIED" and len(manifest["edits"])==10,"manifest scope")
    for path in ("styles.css","founding-500.css"):
        candidate=git("show",BASE+":"+path)
        for e in manifest["edits"]:
            if e["path"]!=path:continue
            require(candidate.count(e["before"])==1,"non-unique canonical edit")
            candidate=candidate.replace(e["before"],e["after"],1)
        require((ROOT/path).read_text(encoding="utf-8")==candidate,"unexpected CSS changes "+path)
    print("R65D PASS: exact 10 paint edits; all HTML, responsive artwork delivery, content, JS, assets and activation controls unchanged")
if __name__=="__main__":main()

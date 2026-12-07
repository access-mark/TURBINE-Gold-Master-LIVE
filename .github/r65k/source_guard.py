import json,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
def git(*args):return subprocess.check_output(["git",*args],cwd=ROOT).decode("utf-8")
m=json.loads((ROOT/".github/r65k/ALTERNATION.json").read_text())
assert m["base"]=="21b51abb8e27f79b4b320e1991005b39d1ec0916"
assert git("rev-parse",m["base"]+"^{tree}").strip()==m["tree"]
assert set(git("diff","--name-only",m["base"],"HEAD").splitlines())=={"index.html","styles.css",".github/r65k/ALTERNATION.json",".github/r65k/source_guard.py",".github/r65k/hero.py",".github/workflows/r65k-homepage-alternating-hero.yml"}
assert len(m["edits"])==2
for e in m["edits"]:
    s=git("show",m["base"]+":"+e["path"])
    assert s.count(e["before"])==1
    assert (ROOT/e["path"]).read_text(encoding="utf-8")==s.replace(e["before"],e["after"],1)
print("R65K_SOURCE_PASS: one exact homepage class addition and one canonical responsive grid variant; all other public source unchanged")

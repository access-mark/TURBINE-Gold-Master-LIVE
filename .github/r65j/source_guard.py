"""R65J exact paint-only canonical source changes."""
import json,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
def git(*args):return subprocess.check_output(["git",*args],cwd=ROOT).decode("utf-8")
m=json.loads((ROOT/".github/r65j/DIVIDERS.json").read_text())
assert m["base"]=="60607e06d15a4b016d3a6b30aea00fbe3bc27877"
assert git("rev-parse",m["base"]+"^{tree}").strip()==m["tree"]
allowed={"styles.css","founding-500.css",".github/r65j/DIVIDERS.json",".github/r65j/source_guard.py",".github/r65j/dividers.py",".github/workflows/r65j-champagne-section-dividers.yml"}
assert set(git("diff","--name-only",m["base"],"HEAD").splitlines())==allowed
assert len(m["edits"])==7
for path in ("styles.css","founding-500.css"):
    s=git("show",m["base"]+":"+path)
    for e in m["edits"]:
        if e["path"]!=path:continue
        assert s.count(e["before"])==1
        s=s.replace(e["before"],e["after"],1)
    assert (ROOT/path).read_text(encoding="utf-8")==s
print("R65J_SOURCE_PASS: seven exact paint-only CSS edits, all HTML/scripts/assets unchanged")

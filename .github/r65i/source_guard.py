"""Exact R65I two-file public source envelope."""
import json,re,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
def git(*args):return subprocess.check_output(["git",*args],cwd=ROOT).decode("utf-8")
def require(ok,msg):
    if not ok:raise AssertionError(msg)
m=json.loads((ROOT/".github/r65i/CONTINUITY_EDITS.json").read_text())
base=m["baseline"]
require(base=="05babd2b2a8d85acaa3ce0cf635c70d992f04066","exact baseline")
require(git("rev-parse",base+"^{tree}").strip()==m["baselineTree"],"baseline tree")
allowed={"index.html","styles.css",".github/r65i/CONTINUITY_EDITS.json",".github/r65i/source_guard.py",".github/r65i/homepage.py",".github/workflows/r65i-narrative-visual-continuity.yml"}
require(set(git("diff","--name-only",base,"HEAD").splitlines())==allowed,"unexpected changed paths")
require(len(m["edits"])==7,"exact edits")
for path in ("index.html","styles.css"):
    original=git("show",base+":"+path)
    expected=original
    for e in m["edits"]:
        if e["path"]!=path:continue
        require(expected.count(e["before"])==1,"ambiguous exact anchor "+path)
        expected=expected.replace(e["before"],e["after"],1)
    require((ROOT/path).read_text(encoding="utf-8")==expected,"unexpected source mutation "+path)
    if path=="index.html":
        body=re.search(r"<main\b[\s\S]*?</main>",expected).group()
        images=re.findall(r'<img\b[^>]*\bsrc="([^"]+)"',body)
        require(images==m["expectedMainImages"] and len(set(images))==len(images)==8,"main visual uniqueness")
        def nonmedia(s):return [a.group() for a in re.finditer(r'<a\b[^>]*href="([^"]+)"[^>]*>',s) if not a.group(1).startswith("assets/")]
        require(nonmedia(original)==nonmedia(expected) and len(nonmedia(expected))==m["nonMediaAnchorCount"],"non-media navigation preservation")
        for src in images:require((ROOT/src).is_file(),"image missing "+src)
        for rexp in (r'\bid="[^"]+"',r'<(?:button|input|select|textarea|form|details|summary)\b[^>]*>',r'<h[1-6]\b[^>]*>[\s\S]*?</h[1-6]>'):
            require(re.findall(rexp,original)==re.findall(rexp,expected),"semantic or control change "+rexp)
print("R65I_SOURCE_PASS: seven exact edits; all eight main image sources unique; all original nonmedia anchor tags, heading elements, IDs and controls retained; all other website files unchanged.")

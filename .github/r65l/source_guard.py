"""Exact R65L edit envelope; protect all unlisted source and activation files."""
import json,subprocess,re,collections
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
M=json.loads((ROOT/".github/r65l/MANIFEST.json").read_text(encoding="utf-8"))
def git(*a): return subprocess.check_output(["git",*a],cwd=ROOT).decode("utf-8")
def check(ok,msg):
    if not ok: raise AssertionError(msg)
def inv(s,p): return collections.Counter(re.findall(p,s,re.I|re.S))
def main():
    base=M["baseline"];check(git("rev-parse",base+"^{tree}").strip()==M["baselineTree"],"baseline tree mismatch")
    changed=set(git("diff","--name-only",base,"HEAD").splitlines())
    source=set(M["sourcePaths"]);allowed=source|{".github/r65l/INDUSTRY_EDITS.json",".github/r65l/MANIFEST.json",".github/r65l/source_guard.py",".github/r65l/geometry.py",".github/r65l/pricing_alignment.py",".github/workflows/r65l-gold-editorial-convergence.yml"}
    check(changed==allowed,"unexpected path inventory: "+str(changed^allowed))
    for p in source:
        old=git("show",base+":"+p);candidate=old
        for edit in M["edits"]:
            if edit["path"]==p:
                check(candidate.count(edit["before"])==1,"nonunique edit "+p);candidate=candidate.replace(edit["before"],edit["after"],1)
        actual=(ROOT/p).read_text(encoding="utf-8");check(actual==candidate,"unexpected source change "+p)
        if p.endswith(".html"):
            for pattern in (r'<img\b[^>]*>',r'<script\b[\s\S]*?</script>',r'<(?:input|button|select|textarea|form|fieldset)\b[^>]*>',r'\bid="[^"]+"'):
                check(inv(old,pattern)==inv(actual,pattern),"protected inventory "+p+" "+pattern)
            if p not in ("index.html","pricing.html"):check(inv(old,r'<a\b[^>]*>')==inv(actual,r'<a\b[^>]*>'),"link inventory "+p)
    pricing=(ROOT/"pricing.html").read_text(encoding="utf-8")
    for tier in (499,599,999,2499,4999):check(f'founding-500.html?tier={tier}#f500-offer' in pricing,"missing founding comparison")
    check('href="trial.html#request">Standard self-service adoption' in (ROOT/"index.html").read_text(encoding="utf-8"),"public trial preview route")
    check(len(list(ROOT.glob("industry-*.html")))==16,"industry inventory")
    print("R65L_SOURCE_PASS "+json.dumps({"sourcePaths":len(source),"exactEdits":len(M["edits"]),"protectedImagesControlsScriptsIds":True,"publicActivationChanges":0}))
if __name__=="__main__":main()

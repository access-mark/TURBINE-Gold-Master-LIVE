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
    source=set(M["sourcePaths"]);allowed=source|{".github/r65l/INDUSTRY_EDITS.json",".github/r65l/MANIFEST.json",".github/r65l/source_guard.py",".github/r65l/geometry.py",".github/r65l/pricing_alignment.py",".github/r65l/cta_geometry.py",".github/r65l/cta_alignment.py",".github/r65l/cta_finish.py",".github/r65l/performance_diagnostic.py",".github/workflows/r65l-gold-editorial-convergence.yml"}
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
    p1="0676705d919c16bc5fa4d406a7c9a2b604426be1"
    check(all(p.startswith(".github/") for p in git("diff","--name-only",p1,"HEAD").splitlines()),"P2 public source differs from P1")
    # Prove that the only CTA change is the count and exact intended href assertion.
    original=git("show",p1+":.github/r58/cta_geometry.py")
    expected_hrefs=["founding-500.html?tier=499#f500-offer","founding-500.html?tier=599#f500-offer","startups.html","founding-500.html?tier=999#f500-offer","founding-500.html?tier=2499#f500-offer","founding-500.html?tier=4999#f500-offer","enterprise.html"]
    replacement='        expect(links).to_have_count(7)\n        expected_hrefs='+json.dumps(expected_hrefs)+'\n        require(links.evaluate_all("els=>els.map(e=>e.getAttribute(\'href\'))")==expected_hrefs,"R65L exact pricing-link inventory")'
    # The source file uses compact JSON formatting for the literal list.
    replacement=replacement.replace(json.dumps(expected_hrefs),json.dumps(expected_hrefs,separators=(",",":")))
    check(original.count("        expect(links).to_have_count(6)")==1,"unexpected historic CTA assertion")
    check((ROOT/".github/r65l/cta_geometry.py").read_text(encoding="utf-8")==original.replace("        expect(links).to_have_count(6)",replacement,1),"CTA geometry weakened or changed")
    for oldpath,newpath,oldimport,newimport in ((".github/r65b/alignment.py",".github/r65l/cta_alignment.py",".github/r58/cta_geometry.py",".github/r65l/cta_geometry.py"),(".github/r65c/finish.py",".github/r65l/cta_finish.py",".github/r65b/alignment.py",".github/r65l/cta_alignment.py")):
        original=git("show",p1+":"+oldpath);check(original.count(oldimport)==1,"historical import inventory")
        check((ROOT/newpath).read_text(encoding="utf-8")==original.replace(oldimport,newimport,1),"historical CTA qualification changed")
    for path in (".github/r64/performance.py",".github/r65h/performance.py",".github/r26/performance_lab.py"):
        check((ROOT/path).read_text(encoding="utf-8")==git("show",p1+":"+path),"performance qualification changed")
    pricing=(ROOT/"pricing.html").read_text(encoding="utf-8")
    for tier in (499,599,999,2499,4999):check(f'founding-500.html?tier={tier}#f500-offer' in pricing,"missing founding comparison")
    check('href="trial.html#request">Standard self-service adoption' in (ROOT/"index.html").read_text(encoding="utf-8"),"public trial preview route")
    check(len(list(ROOT.glob("industry-*.html")))==16,"industry inventory")
    print("R65L_SOURCE_PASS "+json.dumps({"sourcePaths":len(source),"exactEdits":len(M["edits"]),"protectedImagesControlsScriptsIds":True,"publicActivationChanges":0}))
if __name__=="__main__":main()

"""R56: exact bounded catalogue and narrative integration, preserving all public selectors."""
from pathlib import Path
import subprocess,json,re
from html import unescape
ROOT=Path(__file__).resolve().parents[2]
BASE="3de109b67c9e60e2f0dd93d3aff217766afe3374"
SPEC=json.loads((ROOT/".github/r56/catalogue_changes.json").read_text(encoding="utf-8"))
TESTS={".github/r56/catalogue_changes.json",".github/r56/capacity.py",".github/r56/enterprise.py",".github/r56/pricing_alignment.py",".github/r56/source_guard.py",".github/workflows/r56-capacity-profiles.yml"}
def require(ok,msg):
    if not ok:raise AssertionError(msg)
def git(*args):
    return subprocess.check_output(["git",*args],cwd=ROOT)
def main():
    require(SPEC["base"]==BASE,"wrong predecessor")
    expected_paths={"pricing.html","enterprise.html","faq.html","getting-started.html","command.html","guide.html","contact.html","founding-500.html","index.html","my-business.html","styles.css"}
    require(set(SPEC["changes"])==expected_paths,"unexpected public scope")
    changed=set(git("diff","--name-only",BASE,"HEAD").decode().splitlines())
    require(changed==expected_paths|TESTS,"unexpected changed paths: "+str(sorted(changed^(expected_paths|TESTS))))
    for name,edits in SPEC["changes"].items():
        expected=git("show",BASE+":"+name).decode("utf-8")
        for old,new in edits:
            require(expected.count(old)==1,"ambiguous predecessor in "+name)
            expected=expected.replace(old,new,1)
        require((ROOT/name).read_text(encoding="utf-8")==expected,"unapproved change to "+name)
    for name in ("site.js","founding-500.css","founding-500.js","founding-registration.js","telemetry.js","robots.txt","sitemap.xml","sitemap-core.xml","sitemap-industries.xml","sitemap-occupations.xml"):
        require((ROOT/name).read_bytes()==git("show",BASE+":"+name),"protected file changed: "+name)
    pages=sorted(p for p in ROOT.rglob("*.html") if not any(x.startswith(".") for x in p.relative_to(ROOT).parts))
    require(len(pages)==99,"page inventory changed")
    stale=re.compile(r"\b(?:two|2)\s+(?:predefined|fixed|standard)\s+sizes\b|\bmini\s+(?:and|/)\s*standard\b|\bsix\s+(?:(?:standard|fixed)\s+)?capacity\s+(?:packs|profiles)\b|\b35\s+(?:predefined|commercial)\s+configurations\b",re.I)
    dropdown_count=0
    for p in pages:
        name=p.relative_to(ROOT).as_posix()
        h=p.read_text(encoding="utf-8")
        require('content="noindex, follow"' in h,"search hold changed: "+name)
        clean=" ".join(unescape(re.sub(r"<[^>]+>"," ",h)).split())
        require(not stale.search(clean),"obsolete two-size capacity narrative: "+name)
        require(not stale.search(h),"obsolete capacity metadata or embedded text: "+name)
        selectors=re.findall(r"<select\b[^>]*>[\s\S]*?</select>",h,re.I)
        old=git("show",BASE+":"+name).decode("utf-8")
        require(selectors==re.findall(r"<select\b[^>]*>[\s\S]*?</select>",old,re.I),"unexpected selector changes: "+name)
        dropdown_count+=len(selectors)
        require(not re.search(r'capacity-estimator|data-capacity-pack|capacity-pricing\.js',h,re.I),"configurator restored: "+name)
    for p in ROOT.glob("*.js"):
        require(not stale.search(p.read_text(encoding="utf-8")),"obsolete two-size runtime wording: "+p.name)
    pricing=(ROOT/"pricing.html").read_text(encoding="utf-8")
    options=re.findall(r'<div class="capacity-pack-option"><h4>([^<]+)</h4><div class="capacity-pack-price"><strong>([^<]+)</strong><span>([^<]+)</span></div><ul class="value-checks">([\s\S]*?)</ul></div>',pricing)
    actual=[[n,amount,re.findall(r"<li>([^<]+)</li>",allowances)] for n,amount,unit,allowances in options]
    require(actual==SPEC["packs"] and len(actual)==9,"nine-pack catalogue mismatch")
    require(all(unit=="/ month · excl. VAT" for n,a,unit,allowances in options),"capacity VAT label missing")
    require(not (ROOT/"capacity-pricing.js").exists(),"removed configurator restored")
    for name in ("pricing.html","enterprise.html","faq.html","getting-started.html","command.html","guide.html","contact.html","founding-500.html","index.html","my-business.html"):
        h=(ROOT/name).read_text(encoding="utf-8")
        require(all(x in h for x in ("Mini","Standard","Large")),"profile narrative incomplete: "+name)
    print("R56_SOURCE_RESULT "+json.dumps({"source":git("rev-parse","HEAD").decode().strip(),"baseline":BASE,"pages":len(pages),"publicFiles":len(expected_paths),"narrativePages":10,"packProfiles":len(actual),"theoreticalConfigurations":5*(1+len(actual)),"unchangedSelectors":dropdown_count,"oldSizeReferences":0,"vatPreserved":True,"registrationAndSearchHoldsPreserved":True}),flush=True)
if __name__=="__main__":main()

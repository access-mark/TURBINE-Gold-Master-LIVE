"""R53: retain the fully qualified R52P4 tree except the precise Founding 500 calculator preview change."""
from pathlib import Path
import subprocess, json
ROOT=Path(__file__).resolve().parents[2]
BASE="d2da160fe5824c69d878d1a0ac7c6f5531e4b164"
PATHS={"founding-500.html","founding-500.js",".github/r53/experience_qualification.py",".github/r53/capacity.py",".github/r53/enterprise.py",".github/r53/source_guard.py",".github/workflows/r53-founding-enterprise.yml"}
def require(ok,msg):
    if not ok:raise AssertionError(msg)
def git(*args):
    return subprocess.check_output(["git",*args],cwd=ROOT)
def replace(s,old,new):
    require(s.count(old)==1,"unexpected predecessor text")
    return s.replace(old,new,1)
def main():
    changed=set(git("diff","--name-only",BASE,"HEAD").decode().splitlines())
    require(changed==PATHS,"unexpected changed paths: "+str(sorted(changed^PATHS)))
    html=git("show",BASE+":founding-500.html").decode("utf-8")
    expected=replace(replace(html,"Choose one of the four existing Founding 500 eligible capacity bands and a proposed wave to see illustrative monthly and first-year subscription pricing. All amounts exclude VAT. This is not a reservation or contract. Enterprise and additional capacity packs are outside this founding discount preview; sponsored cohorts require separate approval.","Choose one of the five proposed subscription bands, including Large Enterprise, and a proposed wave to see illustrative monthly and first-year subscription pricing. All amounts exclude VAT. The discount preview applies only to the base subscription for the first 12 paid months. Additional capacity packs are excluded. All admissions remain subject to qualified programme eligibility; this is not a reservation or contract. Sponsored cohorts require separate approval."),"<option value=\"2499\">Growing Business · R2,499</option></select>","<option value=\"2499\">Growing Business · R2,499</option><option value=\"4999\">Large Enterprise · R4,999</option></select>")
    require((ROOT/"founding-500.html").read_text(encoding="utf-8")==expected,"unexpected HTML change")
    js=git("show",BASE+":founding-500.js").decode("utf-8")
    expected_js=replace(replace(js,"'2499':'growing-business-plan'}","'2499':'growing-business-plan','4999':'enterprise-plan'}"),"[49900,59900,99900,249900]","[49900,59900,99900,249900,499900]")
    require((ROOT/"founding-500.js").read_text(encoding="utf-8")==expected_js,"unexpected calculator change")
    for file in ("pricing.html","styles.css","founding-500.css","site.js","founding-registration.js","telemetry.js","robots.txt","sitemap.xml"):
        require((ROOT/file).read_bytes()==git("show",BASE+":"+file),"protected file changed: "+file)
    pages=[p for p in ROOT.rglob("*.html") if not any(x.startswith(".") for x in p.relative_to(ROOT).parts)]
    require(len(pages)==99,"public inventory changed")
    for p in pages:require('content="noindex, follow"' in p.read_text(encoding="utf-8"),"indexing hold changed: "+str(p))
    require(not (ROOT/"capacity-pricing.js").exists(),"configurator restored")
    print("R53_SOURCE_RESULT "+json.dumps({"source":git("rev-parse","HEAD").decode().strip(),"baseline":BASE,"publicFiles":2,"previewBands":5,"registrationClientPreserved":True,"pricingCataloguePreserved":True,"searchAndActivationHoldsPreserved":True}),flush=True)
if __name__=="__main__":main()

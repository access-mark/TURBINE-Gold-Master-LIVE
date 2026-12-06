"""R54: exact VAT-label correction on the accepted R53 pricing page, no other public changes."""
from pathlib import Path
import subprocess, json
ROOT=Path(__file__).resolve().parents[2]
BASE="a921a9f7b223fd4e5daa53f27deb9d71a42d5f8e"
PATHS={"pricing.html",".github/r54/capacity.py",".github/r54/enterprise.py",".github/r54/source_guard.py",".github/workflows/r54-vat-pricing.yml"}
CHANGES=[["<span>/ business / month</span>","<span>/ business / month · excl. VAT</span>",5],["<h4>Storage Mini · R199/mo</h4>","<h4>Storage Mini · R199/mo · excl. VAT</h4>",1],["<h4>Storage Standard · R699/mo</h4>","<h4>Storage Standard · R699/mo · excl. VAT</h4>",1],["<h4>Compute Mini · R299/mo</h4>","<h4>Compute Mini · R299/mo · excl. VAT</h4>",1],["<h4>Compute Standard · R999/mo</h4>","<h4>Compute Standard · R999/mo · excl. VAT</h4>",1],["<h4>Scale Mini · R449/mo</h4>","<h4>Scale Mini · R449/mo · excl. VAT</h4>",1],["<h4>Scale Standard · R1,499/mo</h4>","<h4>Scale Standard · R1,499/mo · excl. VAT</h4>",1],["Use consistent VAT treatment for all figures.","Enter all amounts excluding VAT so the comparison uses the same basis as TURBINE pricing.",1],["ILLUSTRATIVE COST COMPARISON</div>","ILLUSTRATIVE COST COMPARISON · EXCL. VAT</div>",1]]
def require(ok,msg):
    if not ok:raise AssertionError(msg)
def git(*args):
    return subprocess.check_output(["git",*args],cwd=ROOT)
def main():
    changed=set(git("diff","--name-only",BASE,"HEAD").decode().splitlines())
    require(changed==PATHS,"unexpected changed paths: "+str(sorted(changed^PATHS)))
    expected=git("show",BASE+":pricing.html").decode("utf-8")
    for old,new,count in CHANGES:
        require(expected.count(old)==count,"unexpected predecessor label: "+old)
        expected=expected.replace(old,new)
    require((ROOT/"pricing.html").read_text(encoding="utf-8")==expected,"unexpected pricing markup, amount, capacity, link or narrative change")
    for name in ("styles.css","site.js","founding-500.css","founding-500.html","founding-500.js","founding-registration.js","telemetry.js","robots.txt","sitemap.xml"):
        require((ROOT/name).read_bytes()==git("show",BASE+":"+name),"protected file changed: "+name)
    require(not (ROOT/"capacity-pricing.js").exists(),"configurator restored")
    pages=[p for p in ROOT.rglob("*.html") if not any(x.startswith(".") for x in p.relative_to(ROOT).parts)]
    require(len(pages)==99,"page inventory changed")
    for p in pages:require('content="noindex, follow"' in p.read_text(encoding="utf-8"),"search hold changed: "+str(p))
    print("R54_SOURCE_RESULT "+json.dumps({"source":git("rev-parse","HEAD").decode().strip(),"baseline":BASE,"publicFiles":1,"subscriptionVatLabels":5,"capacityVatLabels":6,"savingsVatBasis":"exclusive","pricesAndAllowancesPreserved":True,"activationHoldsPreserved":True}),flush=True)
if __name__=="__main__":main()

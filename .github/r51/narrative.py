"""R51: narrow narrative-only release guard; no production activation."""
from pathlib import Path
import subprocess, re, json
from html import unescape

ROOT=Path(__file__).resolve().parents[2]
BASE="388e2ca0e991fd309a7d5985a31002b7d6ee68ec"
PAGES={"index.html","adoption.html","commercial-adoption.html","getting-started.html","business-foundation.html","command.html","security.html","my-business.html","pricing.html"}
ADDED={".github/r51/narrative.py",".github/workflows/r51-narrative.yml"}
def require(ok,message):
    if not ok:raise AssertionError(message)
def git(*args):
    return subprocess.check_output(["git",*args],cwd=ROOT)
def main():
    changed=set(git("diff","--name-only",BASE,"HEAD").decode().splitlines())
    require(changed==PAGES|ADDED,"unexpected changed paths: "+str(sorted(changed^(PAGES|ADDED))))
    pages=[p for p in ROOT.rglob("*.html") if not any(x.startswith(".") for x in p.relative_to(ROOT).parts)]
    require(len(pages)==99,"page inventory changed")
    forbidden=("capacity-estimator","capacity-pricing.js","build the subscription that fits you","data-capacity-pack","capacity-to-savings","corporate and complex enterprise workloads follow separately scoped discovery","corporate and multi-entity adoption requires scoped discovery","complex migrations may require a separately scoped paid discovery","use a paid discovery and blueprint where required","discovery enquiry preview")
    for path in pages:
        html=path.read_text(encoding="utf-8")
        require('content="noindex, follow"' in html,"indexing hold changed: "+str(path))
        text=" ".join(unescape(re.sub(r"<[^>]+>"," ",html)).lower().split())
        for token in forbidden:
            require(token not in text and token not in html.lower(),str(path)+": stale narrative "+token)
    for name in PAGES:
        current=(ROOT/name).read_text(encoding="utf-8")
        old=git("show",BASE+":"+name).decode("utf-8")
        # Preserve document structure and metadata; the only permitted href delta is the old discovery CTA.
        tags=lambda s:re.findall(r"<[^>]+>",s)
        expected=old.replace('href="contact.html#enterprise-enquiry">Discovery enquiry preview','href="pricing.html#capacity-packs">Discovery enquiry preview') if name=="my-business.html" else old
        require(tags(current)==tags(expected),"non-narrative markup change: "+name)
    pricing=(ROOT/"pricing.html").read_text(encoding="utf-8")
    original=git("show",BASE+":pricing.html").decode("utf-8")
    def catalogue(s):
        return re.findall(r'<article class="price-plan[^>]*>[\s\S]*?</article>|<section class="section alt" id="capacity-packs"[\s\S]*?</section>',s)
    require(catalogue(pricing)==catalogue(original) and len(catalogue(pricing))==6,"commercial catalogue changed")
    require(not (ROOT/"capacity-pricing.js").exists(),"configurator runtime restored")
    for path,phrase in {
        "getting-started.html":"For all five subscription bands, including Large Enterprise",
        "adoption.html":"All five subscription bands are intended to start through the same self-service route.",
        "commercial-adoption.html":"All five subscription bands are intended to enter through self-service trial setup",
        "command.html":"customer approval before paid changes",
        "security.html":"Unsupported configurations must fail closed.",
    }.items():
        require(phrase in (ROOT/path).read_text(encoding="utf-8"),"missing narrative control: "+path)
    print("R51_NARRATIVE_RESULT "+json.dumps({"pages":len(pages),"narrativePages":len(PAGES),"changedPaths":sorted(changed),"cataloguePreserved":True,"noindexPreserved":True,"sourceGuard":"PASS"}),flush=True)
if __name__=="__main__":main()

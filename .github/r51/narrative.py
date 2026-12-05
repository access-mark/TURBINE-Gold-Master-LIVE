"""R51P1: narrative and bounded pricing-layout release guard; no production activation."""
from pathlib import Path
import subprocess, re, json
from html import unescape

ROOT=Path(__file__).resolve().parents[2]
BASE="388e2ca0e991fd309a7d5985a31002b7d6ee68ec"
PAGES={"index.html","adoption.html","commercial-adoption.html","getting-started.html","business-foundation.html","command.html","security.html","my-business.html","pricing.html"}
ADDED={".github/r51/narrative.py",".github/workflows/r51-narrative.yml",".github/r51/pricing_alignment.py"}
LAYOUT={"styles.css"}
R51="40223baf780acf318d0c4f92fdbee3ee9fcf30ec"
def require(ok,message):
    if not ok:raise AssertionError(message)
def git(*args):
    return subprocess.check_output(["git",*args],cwd=ROOT)
def restore_pricing_markup(html):
    def restore(m):
        card=m.group(0)
        links=re.search(r'<div class="price-plan-links">((?:<a class="text-link" href="[^"]+">[^<]+</a>){1,2})</div></article>',card)
        require(links is not None,"missing standard secondary link group")
        items=re.findall(r'<a class="text-link" href="[^"]+">[^<]+</a>',links.group(1))
        card=card[:links.start()]+'<p>'+items[0]+'</p></article>'
        if len(items)==2:
            require('id="startup-plan"' in card and 'href="startups.html"' in items[1],"unexpected extra link")
            target='<a class="btn ghost" data-price-amount="599"'
            require(card.count(target)==1,"startup CTA changed")
            card=card.replace(target,'<p>'+items[1]+'</p>'+target,1)
        return card
    restored,n=re.subn(r'<article class="price-plan(?: startup-plan)?" id="[^"]+">[\s\S]*?</article>',restore,html)
    require(n==5,"five pricing cards required")
    return restored
def main():
    changed=set(git("diff","--name-only",BASE,"HEAD").decode().splitlines())
    require(changed==PAGES|ADDED|LAYOUT,"unexpected changed paths: "+str(sorted(changed^(PAGES|ADDED|LAYOUT))))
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
        if name=="pricing.html":current=restore_pricing_markup(current)
        require(current==git("show",R51+":"+name).decode("utf-8"),"previous R51 page changed beyond exact layout correction: "+name)
        old=git("show",BASE+":"+name).decode("utf-8")
        # Preserve document structure and metadata; the only permitted href delta is the old discovery CTA.
        tags=lambda s:re.findall(r"<[^>]+>",s)
        expected=old.replace('href="contact.html#enterprise-enquiry">Discovery enquiry preview','href="pricing.html#capacity-packs">Discovery enquiry preview') if name=="my-business.html" else old
        require(tags(current)==tags(expected),"non-narrative markup change: "+name)
    pricing=restore_pricing_markup((ROOT/"pricing.html").read_text(encoding="utf-8"))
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
    css=git("show",R51+":styles.css").decode("utf-8")
    require(css.count(".price-plan {\n  display: flex;\n  flex-direction: column;\n  background: var(--panel);\n  border-color: color-mix(in srgb,var(--accent) 48%,var(--line));\n}\n")==1,"CSS predecessor block mismatch")
    css=css.replace(".price-plan {\n  display: flex;\n  flex-direction: column;\n  background: var(--panel);\n  border-color: color-mix(in srgb,var(--accent) 48%,var(--line));\n}\n",".price-plan {\n  display: grid;\n  grid-template-columns: minmax(0,1fr);\n  grid-template-rows: subgrid;\n  grid-row: span 9;\n  row-gap: 12px;\n  align-items: start;\n  background: var(--panel);\n  border-color: color-mix(in srgb,var(--accent) 48%,var(--line));\n}\n.price-plan > p {\n  margin: 0;\n}\n.price-plan > .value-checks {\n  grid-template-rows: subgrid;\n  grid-row: span 3;\n  margin: 0;\n  align-items: start;\n}\n.price-plan-links {\n  display: grid;\n  grid-template-columns: minmax(0,1fr);\n  gap: 8px;\n  font-size: .9375rem;\n  line-height: 1.5;\n  overflow-wrap: anywhere;\n}\n",1)
    require(css.count(".price-plan h2 {\n  color: var(--accent);\n  margin: 8px 0;\n  font-size: clamp(1.4rem,2.5vw,2rem);\n  line-height: 1.12;\n}\n")==1,"CSS predecessor block mismatch")
    css=css.replace(".price-plan h2 {\n  color: var(--accent);\n  margin: 8px 0;\n  font-size: clamp(1.4rem,2.5vw,2rem);\n  line-height: 1.12;\n}\n",".price-plan h2 {\n  color: var(--accent);\n  margin: 0;\n  font-size: clamp(1.4rem,1.6vw,2rem);\n  line-height: 1.12;\n}\n",1)
    require(css.count(".price-plan .btn {\n  align-self: flex-start;\n  margin-top: auto;\n  white-space: normal;\n}\n")==1,"CSS predecessor block mismatch")
    css=css.replace(".price-plan .btn {\n  align-self: flex-start;\n  margin-top: auto;\n  white-space: normal;\n}\n",".price-plan > .price-figure {\n  flex-direction: column;\n  align-items: flex-start;\n  gap: 6px;\n  margin: 4px 0;\n}\n.price-plan .btn {\n  justify-self: start;\n  align-self: start;\n  margin: 0;\n  max-width: 100%;\n  white-space: normal;\n}\n",1)
    require((ROOT/"styles.css").read_text(encoding="utf-8")==css,"unexpected stylesheet changes")
    print("R51_NARRATIVE_RESULT "+json.dumps({"pages":len(pages),"narrativePages":len(PAGES),"changedPaths":sorted(changed),"cataloguePreserved":True,"noindexPreserved":True,"sourceGuard":"PASS"}),flush=True)
if __name__=="__main__":main()

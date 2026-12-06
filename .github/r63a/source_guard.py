"""R63A: exact approved artwork admission and bounded public-page implementation."""
from pathlib import Path
import subprocess,re,hashlib
ROOT=Path(__file__).resolve().parents[2]
BASE="72c9bd151e627d864e9fd272dfe81ece836a58a9"
def git(*args):return subprocess.check_output(["git",*args],cwd=ROOT)
def require(ok,msg):
    if not ok:raise AssertionError(msg)
def main():
    pages=sorted(p for p in ROOT.rglob("*.html") if not any(x.startswith(".") for x in p.relative_to(ROOT).parts))
    require(len(pages)==100,"page inventory")
    changed=set(git("diff","--name-only",BASE,"HEAD").decode().splitlines())
    require(all(x in ("index.html","trade-partnerships.html","assets/turbine-r63-partner-1672.webp") or x.startswith(".github/r63a/") or x==".github/workflows/r63a-approved-artwork.yml" for x in changed),"unauthorised changed path")
    for p in pages:
        name=p.relative_to(ROOT).as_posix();s=p.read_text(encoding="utf-8")
        require('content="noindex, follow"' in s,"indexing hold "+name)
        pre="/" if name=="404.html" else "../" if name.startswith("roles/") else ""
        for label in ("Main navigation","Mobile navigation","Website navigation"):
            m=re.search(r'<nav\b[^>]*aria-label="'+label+r'"[^>]*>[\s\S]*?</nav>',s)
            require(m and 'href="'+pre+'trade-partnerships.html"' in m.group(),"missing "+label+" "+name)
        mainnav=re.search(r'<nav\b[^>]*aria-label="Main navigation"[^>]*>[\s\S]*?</nav>',s).group()
        require(re.search(r'</details><a\b[^>]*href="'+re.escape(pre)+r'trade-partnerships\.html"[^>]*>Partnerships</a>',mainnav),"partnership not top-level "+name)
        require('href="'+pre+'journeys.html"' in mainnav,"journeys lost "+name)
        guide=re.search(r'<nav\b[^>]*aria-label="Choose your guided route"[^>]*>[\s\S]*?</nav>',s)
        require(guide and 'href="'+pre+'trade-partnerships.html"' in guide.group() and "I want to grow my business network" in guide.group(),"guide route "+name)
        f=re.search(r'<footer\b[^>]*>[\s\S]*?</footer>',s)
        require(f and 'href="'+pre+'trade-partnerships.html"' in f.group(),"footer "+name)
        if name=="trade-partnerships.html":
            require(not re.search(r'<(?:form|input|select|textarea)\b',s,re.I),"new active form")
            continue
        old=git("show",BASE+":"+name).decode("utf-8")
        for tag in ("form","select"):
            pat=rf"<{tag}\b[^>]*>[\s\S]*?</{tag}>"
            require(re.findall(pat,s,re.I)==re.findall(pat,old,re.I),"form or selector changed "+name)
        if name.startswith("roles/"):
            require(re.search(r'<main\b[\s\S]*?</main>',s).group()==re.search(r'<main\b[\s\S]*?</main>',old).group(),"occupation content changed "+name)
    for name in ("styles.css","site.js","website-guide.js","founding-500.css","founding-500.js","founding-registration.js","telemetry.js","robots.txt","sitemap.xml","sitemap-core.xml","sitemap-industries.xml","sitemap-occupations.xml"):
        require((ROOT/name).read_bytes()==git("show",BASE+":"+name),"protected file changed "+name)
    s=(ROOT/"pricing.html").read_text();old=git("show",BASE+":pricing.html").decode()
    for pat,n in [(r'<article class="price-plan[^"]*"[^>]*>[\s\S]*?</article>',5),(r'<div class="capacity-pack-option">[\s\S]*?</ul></div>',9)]:
        require(len(re.findall(pat,s))==n and re.findall(pat,s)==re.findall(pat,old),"price catalogue changed")
    s=(ROOT/"founding-500.html").read_text();old=git("show",BASE+":founding-500.html").decode()
    for id in ("f500-registration","f500-waves","f500-offer"):
        pat=rf'<section\b[^>]*id="{id}"[^>]*>[\s\S]*?</section>'
        require(re.search(pat,s).group()==re.search(pat,old).group(),"founding section changed "+id)
    home=(ROOT/"index.html").read_text()
    require(home.index('id="founding-500"')<home.index('id="market-routes"')<home.index('id="r15-product-hero"'),"homepage hierarchy")
    require(sum('id="trade-network"' in p.read_text() for p in pages if re.fullmatch(r"industry-\d\d.html",p.name))==16,"sector coverage")
    old_home=git("show",BASE+":index.html").decode()
    hero=r'<section\b[^>]*id="founding-500"[^>]*>[\s\S]*?</section>'
    require(re.search(hero,home).group()==re.search(hero,old_home).group(),"Founding 500 hero changed")
    for p in pages:
        if re.fullmatch(r"industry-\d\d.html",p.name):
            raw=p.read_text(encoding="utf-8")
            require(raw.index('id="trade-network"')<raw.rindex('class="narrative-next"'),"partner section after closing CTA "+p.name)
    partner=(ROOT/"trade-partnerships.html").read_text(encoding="utf-8")
    for id in ("partner-economics","partner-outcomes","partner-questions","how-partnerships-work"):
        require(partner.count('id="'+id+'"')==1,"partner content "+id)
    require("R598,800" in partner and "not a sponsorship quotation" in partner,"illustrative commercial boundary")
    asset=ROOT/"assets/turbine-r63-partner-1672.webp"
    require(asset.is_file(),"APPROVED_ARTWORK_MISSING: upload the exact R63 WebP to the candidate branch")
    raw=asset.read_bytes()
    require(len(raw)==91648 and hashlib.sha256(raw).hexdigest()=="cce8b18509c994031de3ae74574d791edba56110aa22e06c3006f72e4e477c25","approved asset bytes changed")
    old_partner=git("show",BASE+":trade-partnerships.html").decode("utf-8")
    block=r'<section class="page-hero" id="market-routes"[\s\S]*?</section>'
    section=r'<section class="section" id="how-partnerships-work"[\s\S]*?</section>'
    diagram=r'<svg\b[\s\S]*?</svg>'
    original_home=re.search(diagram,re.search(block,old_home).group()).group()
    original_partner=re.search(diagram,re.search(section,old_partner).group()).group()
    require(original_home==original_partner,"baseline diagrams differ")
    image="<a aria-label=\"Open full-size TURBINE Trade Partnerships illustration\" href=\"assets/turbine-r63-partner-1672.webp\" rel=\"noopener\" target=\"_blank\"><img alt=\"One partner. An entire business network. Multiply your reach. A partner organisation funds independent BusinessOS subscriptions for customers, suppliers and dealers through governed TURBINE distribution. Illustrative model only; every business retains its own data and authority.\" decoding=\"async\" height=\"941\" loading=\"lazy\" src=\"assets/turbine-r63-partner-1672.webp\" width=\"1672\"/></a>"
    headline="<div class=\"eyebrow\">ONE PARTNER. AN ENTIRE BUSINESS NETWORK.</div><h3>Multiply your reach.</h3><p>Annual sponsored subscriptions through the commercial relationships you already have.</p>"
    require(home==old_home.replace(headline+original_home,image+'<p>Annual sponsored subscriptions through the commercial relationships you already have.</p>',1),"homepage changes outside approved artwork placement")
    require(partner==old_partner.replace(original_partner,image,1),"partner page changes outside approved artwork placement")
    require(home.count(image)==1 and partner.count(image)==1,"approved artwork placement inventory")
    print("R63A_SOURCE_RESULT PASS: exact approved artwork and two public placements, original commercial controls and all other 98 pages preserved")
if __name__=="__main__":main()

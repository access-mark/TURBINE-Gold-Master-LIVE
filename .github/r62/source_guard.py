"""R62: identical diagram-only correction on two pages against accepted R61."""
from pathlib import Path
import subprocess,re
ROOT=Path(__file__).resolve().parents[2]
BASE="fd15a2e181607795e3f80efe08258c9a7a142e64"
def git(*args):return subprocess.check_output(["git",*args],cwd=ROOT)
def require(ok,msg):
    if not ok:raise AssertionError(msg)
def main():
    pages=sorted(p for p in ROOT.rglob("*.html") if not any(x.startswith(".") for x in p.relative_to(ROOT).parts))
    require(len(pages)==100,"page inventory")
    changed=set(git("diff","--name-only",BASE,"HEAD").decode().splitlines())
    require(all(x in ("index.html","trade-partnerships.html") or x.startswith(".github/r62/") or x==".github/workflows/r62-network-padding.yml" for x in changed),"unauthorised changed path")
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
    block=r'<section class="page-hero" id="market-routes"[\s\S]*?</section>'
    require(len(re.findall(block,home))==1 and len(re.findall(block,old_home))==1,"homepage partner block inventory")
    require(re.sub(block,"",home)==re.sub(block,"",old_home),"source outside homepage partnership block changed")
    require(sorted(re.findall(r'href="([^"]+)"',re.search(block,home).group()))==sorted(re.findall(r'href="([^"]+)"',re.search(block,old_home).group())),"partner link inventory changed")
    require('class="split"' in re.search(block,home).group() and 'class="scale-note"' in re.search(block,home).group(),"native layout classes")
    # The diagram alone may change; exact comparison follows below.
    old_partner=git("show",BASE+":trade-partnerships.html").decode("utf-8")
    section=r'<section class="section" id="how-partnerships-work"[\s\S]*?</section>'
    require(len(re.findall(section,partner))==1 and len(re.findall(section,old_partner))==1,"partner section inventory")
    require(re.sub(section,"",partner)==re.sub(section,"",old_partner),"source outside partner section changed")
    new_section=re.search(section,partner).group();old_section=re.search(section,old_partner).group()
    def prose(s):
        return re.findall(r'<(?:h2|h3|p)\b[^>]*>[\s\S]*?</(?:h2|h3|p)>',re.sub(r'<svg\b[\s\S]*?</svg>',"",s))
    require(prose(new_section)==prose(old_section),"partner narrative changed")
    require(re.findall(r'href="([^"]+)"',new_section)==re.findall(r'href="([^"]+)"',old_section),"partner CTAs changed")
    require('class="split"' in new_section and 'class="enterprise-scope-followup"' in new_section,"native spacing components missing")
    compact=re.search(r'<svg\b[\s\S]*?</svg>',re.search(block,home).group()).group()
    require(compact in new_section,"qualified homepage diagram not reused")
    diagram=r'<svg\b[\s\S]*?</svg>'
    original_home=re.search(diagram,re.search(block,old_home).group()).group()
    original_partner=re.search(diagram,old_section).group()
    require(original_home==original_partner,"baseline diagram divergence")
    require(home==old_home.replace(original_home,compact,1),"homepage changed outside SVG")
    require(partner==old_partner.replace(original_partner,compact,1),"partner page changed outside SVG")
    require(compact!=original_home and 'viewBox="0 0 600 274"' in compact,"diagram padding geometry")
    require(compact.count('y="177" width="176" height="88"')==3,"node inventory")
    for name in ("Customers","Suppliers","Dealers"):
        require(compact.count(">"+name+"</text>")==1,"node label "+name)
    require(compact.count(">Independent</text>")==3 and compact.count(">BusinessOS</text>")==3,"node subtitles")

    print("R62_SOURCE_RESULT PASS: 100 direct navigation and guide routes, 16 sector placements, five prices, nine packs, unchanged Founding 500, original forms and indexing holds")
if __name__=="__main__":main()

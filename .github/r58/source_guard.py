"""R58 source preservation and closed commercial route."""
from pathlib import Path
import subprocess,re
ROOT=Path(__file__).resolve().parents[2]
BASE="73a8e6de64935cc7da343ee68b3800e46c2bcc0b"
def git(*args):return subprocess.check_output(["git",*args],cwd=ROOT)
def require(ok,msg):
    if not ok:raise AssertionError(msg)
def main():
    pages=sorted(p for p in ROOT.rglob("*.html") if not any(x.startswith(".") for x in p.relative_to(ROOT).parts))
    require(len(pages)==100,"page inventory")
    changed=set(git("diff","--name-only",BASE,"HEAD").decode().splitlines())
    require(all(x.endswith(".html") or x.startswith(".github/r58/") or x==".github/workflows/r58-trade-partnerships.yml" for x in changed),"unauthorised changed path")
    for p in pages:
        name=p.relative_to(ROOT).as_posix();s=p.read_text(encoding="utf-8")
        require('content="noindex, follow"' in s,"indexing hold "+name)
        pre="/" if name=="404.html" else "../" if name.startswith("roles/") else ""
        for label in ("Main navigation","Mobile navigation","Website navigation"):
            m=re.search(r'<nav\b[^>]*aria-label="'+label+r'"[^>]*>[\s\S]*?</nav>',s)
            require(m and 'href="'+pre+'trade-partnerships.html"' in m.group(),"missing "+label+" "+name)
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
    for name in ("styles.css","site.js","founding-500.css","founding-500.js","founding-registration.js","telemetry.js","robots.txt","sitemap.xml","sitemap-core.xml","sitemap-industries.xml","sitemap-occupations.xml"):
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
    print("R58_SOURCE_RESULT PASS: 100 pages, 16 sectors, five prices, nine packs, original forms and indexing holds")
if __name__=="__main__":main()

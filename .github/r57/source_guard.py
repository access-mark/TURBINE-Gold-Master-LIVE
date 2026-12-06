"""R57: exact narrative integration and closed sponsored acquisition preview."""
from pathlib import Path
import subprocess,json,re
ROOT=Path(__file__).resolve().parents[2]
BASE="866520eee03f263b6136095bb03857839e987e06"
SPEC=json.loads((ROOT/".github/r57/changes.json").read_text(encoding="utf-8"))
PUBLIC={"index.html","enterprise.html","pricing.html","founding-500.html","contact.html","faq.html","getting-started.html","command.html","commercial-adoption.html","guide.html","my-business.html"}
TESTS={".github/r57/changes.json",".github/r57/source_guard.py",".github/r57/enterprise.py",".github/workflows/r57-trade-partnerships.yml"}
def require(ok,msg):
    if not ok:raise AssertionError(msg)
def git(*args):
    return subprocess.check_output(["git",*args],cwd=ROOT)
def main():
    require(SPEC["base"]==BASE and set(SPEC["changes"])==PUBLIC,"unexpected scope")
    changed=set(git("diff","--name-only",BASE,"HEAD").decode().splitlines())
    require(changed==PUBLIC|TESTS,"unexpected changed paths: "+str(sorted(changed^(PUBLIC|TESTS))))
    for name,edits in SPEC["changes"].items():
        expected=git("show",BASE+":"+name).decode("utf-8")
        for old,new in edits:
            require(expected.count(old)==1,"ambiguous predecessor: "+name)
            expected=expected.replace(old,new,1)
        require((ROOT/name).read_text(encoding="utf-8")==expected,"unexpected public delta: "+name)
    for name in ("styles.css","site.js","founding-500.css","founding-500.js","founding-registration.js","telemetry.js","robots.txt","sitemap.xml","sitemap-core.xml","sitemap-industries.xml","sitemap-occupations.xml"):
        require((ROOT/name).read_bytes()==git("show",BASE+":"+name),"protected file changed: "+name)
    pages=sorted(p for p in ROOT.rglob("*.html") if not any(x.startswith(".") for x in p.relative_to(ROOT).parts))
    require(len(pages)==99,"page inventory changed")
    selectors=0;forms=0
    for p in pages:
        name=p.relative_to(ROOT).as_posix()
        current=p.read_text(encoding="utf-8")
        previous=git("show",BASE+":"+name).decode("utf-8")
        if name=="contact.html":
            previous=previous.replace("<option>Partnership enquiry</option></select>","<option>Partnership enquiry</option><option>Trade partnership sponsorship</option></select>",1)
        require('content="noindex, follow"' in current,"indexing hold changed: "+name)
        for tag in ("select","form"):
            pattern=rf"<{tag}\b[^>]*>[\s\S]*?</{tag}>"
            new=re.findall(pattern,current,re.I);old=re.findall(pattern,previous,re.I)
            require(new==old,"unexpected "+tag+" change: "+name)
            if tag=="select":selectors+=len(new)
            else:forms+=len(new)
        require(not re.search(r"capacity-estimator|data-capacity-pack|capacity-pricing\.js",current,re.I),"configurator restored: "+name)
    current=(ROOT/"pricing.html").read_text(encoding="utf-8")
    old=git("show",BASE+":pricing.html").decode("utf-8")
    for pattern,count in [(r'<article class="price-plan[^"]*"[^>]*>[\s\S]*?</article>',5),(r'<div class="capacity-pack-option">[\s\S]*?</ul></div>',9)]:
        a=re.findall(pattern,current);b=re.findall(pattern,old)
        require(len(a)==count and a==b,"existing price catalogue changed")
    home=(ROOT/"index.html").read_text(encoding="utf-8")
    require(home.count('id="market-routes"')==1 and 'href="founding-500.html#f500-registration"' in home,"direct market route missing")
    for name in PUBLIC-{"enterprise.html"}:
        require('href="enterprise.html#trade-partnerships"' in (ROOT/name).read_text(encoding="utf-8"),"missing canonical partnership route: "+name)
    enterprise=(ROOT/"enterprise.html").read_text(encoding="utf-8")
    require(enterprise.count('id="trade-partnerships"')==1 and 'href="contact.html#trade-partnership-enquiry"' in enterprise,"missing partner entry")
    founding=(ROOT/"founding-500.html").read_text(encoding="utf-8")
    old=git("show",BASE+":founding-500.html").decode("utf-8")
    for id in ("f500-registration","f500-waves","f500-offer"):
        pattern=rf'<section\b[^>]*id="{id}"[^>]*>[\s\S]*?</section>'
        require(re.search(pattern,founding).group()==re.search(pattern,old).group(),"founding offer or registration changed: "+id)
    require("do not consume the 500 public places" in founding,"independent founding allocation missing")
    require(not (ROOT/"capacity-pricing.js").exists(),"configurator restored")
    print("R57_SOURCE_RESULT "+json.dumps({"source":git("rev-parse","HEAD").decode().strip(),"baseline":BASE,"pages":len(pages),"publicPagesChanged":len(PUBLIC),"selectors":selectors,"forms":forms,"newOptions":1,"newEndpoints":0,"foundingAllocationPreserved":True,"fivePlansNinePacksPreserved":True,"allSearchAndActivationHoldsPreserved":True}),flush=True)
if __name__=="__main__":main()

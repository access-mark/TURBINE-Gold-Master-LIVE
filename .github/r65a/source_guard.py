"""R65A exact corrective scope and non-public sitemap rehearsal."""
from pathlib import Path
import json, re, subprocess, xml.etree.ElementTree as ET
ROOT=Path(__file__).resolve().parents[2]
BASE="6fd24e09da4b64ed6f55d649ac992ae0e895e009"
def git(*a):return subprocess.check_output(["git",*a],cwd=ROOT).decode("utf-8")
def require(ok,msg):
    if not ok:raise AssertionError(msg)
def read(p):return (ROOT/p).read_text(encoding="utf-8")
def previous(p):return git("show",BASE+":"+p)
def main():
    expected={"faq.html","security.html",".github/r63/page-visual-register.json",".github/r64/asset-manifest.json",".github/r65a/RELEASE_READINESS.md",".github/r65a/source_guard.py",".github/workflows/r65a-gold-readiness.yml"}
    expected|={".github/r65a/indexing-candidate/"+p for p in ("sitemap.xml","sitemap-core.xml","sitemap-industries.xml","sitemap-occupations.xml")}
    require(set(git("diff","--name-only",BASE,"HEAD").splitlines())==expected,"unexpected source changes")
    pages={p.relative_to(ROOT).as_posix() for p in ROOT.rglob("*.html") if not any(x.startswith(".") for x in p.relative_to(ROOT).parts)}
    require(len(pages)==100,"page inventory")
    for p in sorted(pages):
        src=previous(p);actual=read(p)
        require(actual.count('content="noindex, follow" name="robots"')==1,"index hold "+p)
        if p in ("faq.html","security.html"):
            nav=re.search(r'<div class="chapter-links" id="page-chapters">([\s\S]*?)</div>',src)
            ids=re.findall(r'href="#([^"]+)"',nav.group(1))
            require(len(ids)==(13 if p=="faq.html" else 9) and len(set(ids))==len(ids),"chapter inventory "+p)
            for n,id in enumerate(ids,1):
                pattern=r'(<section id="'+re.escape(id)+r'"><div class="eyebrow">)[^<]+(</div>)'
                src,count=re.subn(pattern,lambda m:m.group(1)+f"{n:02d} / {len(ids):02d}"+m.group(2),src)
                require(count==1,"chapter label "+id)
        require(src==actual,"unexpected public HTML changes "+p)
    reg=json.loads(read(".github/r63/page-visual-register.json"));oldreg=json.loads(previous(".github/r63/page-visual-register.json"))
    require(reg["counts"]==oldreg["counts"] and len(reg["entries"])==100,"visual inventory")
    for old,new in zip(oldreg["entries"],reg["entries"]):
        if old["release"]=="R64":
            old.update(status="implemented-qualified-deployed-r64p4",deployedCommit=BASE,qualificationRun=47680397795)
        require(old==new,"unexpected visual register change "+new["path"])
    old=json.loads(previous(".github/r64/asset-manifest.json"));actual=json.loads(read(".github/r64/asset-manifest.json"))
    old.update(status="R64P4_QUALIFIED_DEPLOYED",deployedCommit=BASE,qualifiedHead="df1ff7c11ca4ac1af5d18910aa66dddf8780dfd6",qualificationRun=47680397795,qualificationJobs={"passed":28,"total":28},deploymentRun=47681186406)
    require(old==actual,"artwork evidence changed")
    plan=json.loads(read(".github/r58/INDEXING_RELEASE_PLAN.json"))
    require(plan["status"]=="PROPOSED_ONLY_DO_NOT_APPLY","index authority")
    held={x["path"] for x in plan["held"]};eligible={x["path"] for group in plan["groups"].values() for x in group}
    require(len(eligible)==93 and len(held)==7 and not eligible&held and eligible|held==pages,"page partition")
    ns={"s":"http://www.sitemaps.org/schemas/sitemap/0.9"}
    candidate=ROOT/".github/r65a/indexing-candidate";origin="https://www.turbine-os.com"
    all_urls=[]
    for group,count in (("core",48),("industries",16),("occupations",29)):
        locs=[x.text for x in ET.parse(candidate/("sitemap-"+group+".xml")).findall("s:url/s:loc",ns)]
        require(len(locs)==count and set(locs)=={x["url"] for x in plan["groups"][group]},"sitemap inventory "+group)
        all_urls+=locs
    require(len(all_urls)==len(set(all_urls))==93,"duplicate candidate URLs")
    require(not set(all_urls)&{x["url"] for x in plan["held"]},"held page included")
    require({origin+"/enterprise.html",origin+"/trade-partnerships.html"}<=set(all_urls),"missing strategic pages")
    index=[x.text for x in ET.parse(candidate/"sitemap.xml").findall("s:sitemap/s:loc",ns)]
    require(len(index)==3 and set(index)=={origin+"/sitemap-"+x+".xml" for x in plan["groups"]},"sitemap index")
    require("enabled:false" in read("founding-registration.js"),"registration hold")
    print("R65A PASS: exact two-page chapter correction, R64P4 metadata reconciliation, 93 staged URLs, seven held pages, all 100 noindex and unchanged public sitemap/activation controls")
if __name__=="__main__":main()

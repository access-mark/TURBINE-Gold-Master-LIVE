"""R31 read-only search release admission, never activates indexing."""
import json,subprocess,hashlib
from pathlib import Path
from html.parser import HTMLParser
from urllib.parse import urlsplit
ROOT=Path(__file__).resolve().parents[2]
BASE="cf6ce18dcd75da8473affcd289a69dc5c8d35222"
def git(*args):return subprocess.check_output(["git",*args],cwd=ROOT)
def require(ok,msg):
    if not ok:raise RuntimeError(msg)
class Page(HTMLParser):
    def __init__(self,raw):
        super().__init__(convert_charrefs=True);self.meta=[];self.canon=[];self.images=[];self.feed(raw.decode("utf-8"));self.close()
    def handle_starttag(self,t,attrs):
        a=dict(attrs)
        if t=="meta" and a.get("name","").lower()=="robots":self.meta.append(a.get("content"))
        if t=="link" and a.get("rel")=="canonical":self.canon.append(a.get("href"))
        if t=="img":self.images.append(a)
    handle_startendtag=handle_starttag
def main():
    plan=json.loads((ROOT/".github/r22/INDEXING_RELEASE_PLAN.json").read_text())
    release=json.loads((ROOT/".github/r31/SEARCH_ADMISSION.json").read_text())
    require(release["indexingAuthority"]=="NOT_GRANTED" and release["googleOwnership"]=="UNVERIFIED" and release["bingOwnership"]=="UNVERIFIED","authority mismatch")
    require(plan["status"]=="PROPOSED_ONLY_DO_NOT_APPLY","plan authority changed")
    pages=sorted(p.relative_to(ROOT).as_posix() for p in ROOT.rglob("*.html") if not any(s.startswith(".") for s in p.relative_to(ROOT).parts))
    require(len(pages)==98,"page inventory")
    for p in pages:
        now=Page((ROOT/p).read_bytes());old=Page(git("show",BASE+":"+p))
        require(now.meta==old.meta==["noindex, follow"],"indexing hold "+p)
        require(now.canon==old.canon,"canonical changed "+p)
        require(len(now.images)==len(old.images),"image inventory changed "+p)
        for a,b in zip(now.images,old.images):
            require(a==b,"image source/alt/geometry changed "+p)
    protected=["CNAME","robots.txt","sitemap.xml","sitemap-core.xml","sitemap-industries.xml","sitemap-occupations.xml","founding-registration.js","telemetry.js"]
    for p in protected:require((ROOT/p).read_bytes()==git("show",BASE+":"+p),"protected file changed "+p)
    report={"source":git("rev-parse","HEAD").decode().strip(),"baseline":BASE,"noindex":len(pages),"proposedIndexable":sum(len(g) for g in plan["groups"].values()),"held":len(plan["held"]),"protectedFiles":protected,"googleOwnership":release["googleOwnership"],"bingOwnership":release["bingOwnership"],"indexingAuthority":release["indexingAuthority"],"technicalReadiness":"PASS_IF_ALL_WORKFLOW_JOBS_PASS","commercialRelease":"HOLD"}
    require(report["proposedIndexable"]==91 and report["held"]==7,"release partition")
    Path("/tmp/r31-search-admission.json").write_text(json.dumps(report,indent=2)+"\n");print("R31_RESULT "+json.dumps(report),flush=True)
if __name__=="__main__":main()

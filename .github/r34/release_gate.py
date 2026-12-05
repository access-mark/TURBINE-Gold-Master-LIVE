"""R34 integrated source boundary. Public website preview, never commercial activation."""
import json,subprocess,hashlib
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
BASE="cf6ce18dcd75da8473affcd289a69dc5c8d35222"
ALLOWED={"site.js","website-guide.js","pricing.html","founding-500.html","founding-500.js"}
def git(*a):return subprocess.check_output(["git",*a],cwd=ROOT)
def require(ok,msg):
    if not ok:raise RuntimeError(msg)
def inventory(ref):
    result={}
    for row in git("ls-tree","-r","-z",ref).split(b"\0"):
        if not row:continue
        meta,path=row.split(b"\t",1);mode,kind,sha=meta.decode().split();p=path.decode()
        if kind=="blob" and not p.startswith(".github/"):result[p]=(mode,sha)
    return result
def main():
    old,new=inventory(BASE),inventory("HEAD")
    require(set(old)==set(new),"public inventory changed")
    delta={p for p in old if old[p]!=new[p]}
    require(delta==ALLOWED,"public delta outside approved scope: "+str(sorted(delta)))
    require(not (ROOT/".github/workflows/r29-asset-materialisation.yml").exists(),"temporary staging workflow present")
    require(git("status","--porcelain")==b"","working tree differs from candidate")
    for p in ("founding-registration.js","telemetry.js","styles.css","CNAME","robots.txt","sitemap.xml"):
        require(old[p]==new[p],"protected file changed "+p)
    require(b"enabled:false" in (ROOT/"founding-registration.js").read_bytes(),"registration enabled")
    require(b"connectWithConsent(){return false;}" in (ROOT/"telemetry.js").read_bytes(),"telemetry hold changed")
    for p in (ROOT/".github/r31/SEARCH_ADMISSION.json",ROOT/".github/r33/COMMERCIAL_ADMISSION.json"):
        obj=json.loads(p.read_text())
        if "authority" in obj:require(all(v=="NOT_GRANTED" for v in obj["authority"].values()),"commercial authority changed")
        else:require(obj["indexingAuthority"]=="NOT_GRANTED","index authority changed")
    assets=[p for p in old if p.startswith("assets/")]
    require(all(old[p]==new[p] for p in assets),"asset change")
    pages=[p for p in old if p.endswith(".html")]
    require(len(pages)==98,"HTML inventory changed")
    report={"source":git("rev-parse","HEAD").decode().strip(),"baseline":BASE,"publicFiles":len(old),"changedPublicFiles":sorted(delta),"unchangedPublicFiles":len(old)-len(delta),"protectedAssets":len(assets),"pages":len(pages),"registration":"HOLD","indexing":"HOLD","telemetry":"LOCAL_PREVIEW_ONLY","productionAuthority":"NOT_GRANTED","disposition":"WEBSITE_PREVIEW_CANDIDATE_ONLY"}
    Path("/tmp/r34-source.json").write_text(json.dumps(report,indent=2)+"\n");print("R34_SOURCE_RESULT "+json.dumps(report),flush=True)
if __name__=="__main__":main()

"""R38: exact-source and historical-branch reconciliation; no public changes."""
import hashlib,json,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
BASE="52f5d328ef89be1d263205b65781d2934c9e084a"
def git(*a):return subprocess.check_output(["git",*a],cwd=ROOT)
def require(ok,msg):
    if not ok:raise RuntimeError(msg)
def inventory(ref):
    out={}
    for row in git("ls-tree","-r","-z",ref).split(b"\0"):
        if not row:continue
        meta,path=row.split(b"\t",1);mode,kind,blob=meta.decode().split();path=path.decode()
        if kind=="blob":out[path]=(mode,blob)
    return out
def main():
    manifest=json.loads((ROOT/".github/r38/GOLD_BASELINE.json").read_text())
    require(manifest["baseline"]==BASE and manifest["baselineTree"]==git("rev-parse",BASE+"^{tree}").decode().strip(),"baseline identity")
    require(git("status","--porcelain")==b"","dirty source")
    old,new=inventory(BASE),inventory("HEAD")
    public={p:v for p,v in new.items() if not p.startswith(".github/")}
    expected={r["path"]:(r["mode"],r["blob"]) for r in manifest["publicFiles"]}
    require(public==expected=={p:v for p,v in old.items() if not p.startswith(".github/")},"public tree changed")
    require(len(public)==150 and sum(p.endswith(".html") for p in public)==98,"public population")
    require(all(new.get(p)==v for p,v in old.items()),"accepted historical file changed or removed")
    added=set(new)-set(old)
    require(all(p.startswith(".github/r38/") or p==".github/workflows/r38-gold-qualification.yml" for p in added),"unexpected source addition")
    receipts=[]
    for row in manifest["publicFiles"]:
        p=row["path"];b=(ROOT/p).read_bytes()
        require(len(b)==row["bytes"],"size mismatch "+p)
        require(hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()==row["blob"],"working file mismatch "+p)
        receipts.append({"path":p,"sha256":hashlib.sha256(b).hexdigest(),"bytes":len(b),"served":row["served"]})
    branch_rows=[]
    for r in manifest["branches"]:
        require(subprocess.run(["git","merge-base","--is-ancestor",r["head"],"HEAD"],cwd=ROOT).returncode==0,"branch not reconciled "+r["branch"])
        if r["disposition"]=="ANCESTOR_OF_BASELINE":
            require(subprocess.run(["git","merge-base","--is-ancestor",r["head"],BASE],cwd=ROOT).returncode==0,"incorrect prior ancestry "+r["branch"])
        branch_rows.append(r)
    require(len(branch_rows)==24,"branch population")
    for r in manifest["archivedFiles"]:
        require(new.get(r["archive"])==(r["mode"],r["blob"]),"archive changed")
        require((ROOT/r["archive"]).read_bytes()==git("show",manifest["archiveCommit"]+":"+r["original"]),"archive bytes mismatch")
        require(r["original"] not in new,"obsolete file activated")
    require(not any(p.endswith("r21-qualification.yml") and p.startswith(".github/workflows/") for p in new),"obsolete workflow activated")
    require(not (ROOT/".github/workflows/r29-asset-materialisation.yml").exists(),"temporary staging workflow restored")
    require(b"Object.freeze({enabled:false,apiBase:'',privacyNoticeVersion:''})" in (ROOT/"founding-registration.js").read_bytes(),"registration hold")
    require(b"connectWithConsent(){return false;}" in (ROOT/"telemetry.js").read_bytes(),"telemetry hold")
    for path in public:
        if path.endswith(".html"):require((ROOT/path).read_bytes().count(b'content="noindex, follow" name="robots"')==1,"index hold "+path)
    r={"source":git("rev-parse","HEAD").decode().strip(),"baseline":BASE,"publicFiles":len(public),"servedFiles":sum(x["served"] for x in receipts),"pages":98,"publicChanges":0,"reconciledBranches":len(branch_rows),"historicalArchivedFiles":len(manifest["archivedFiles"]),"receipts":receipts,"activation":manifest["activation"]}
    Path("/tmp/r38-source.json").write_text(json.dumps(r,indent=2)+"\n")
    print("R38_SOURCE_RESULT "+json.dumps({k:v for k,v in r.items() if k!="receipts"}),flush=True)
if __name__=="__main__":main()

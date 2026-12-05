"""R35: seal the existing R23 search rehearsal against R34, without activation.
No working-source changes, deployment, DNS changes, account access or submissions.
"""
import hashlib,json,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
BASE="dde5ed022a01e4ab225f0224cabf0483bff784ba"
OUT=Path("/tmp/r35-search-review")
def git(*a):return subprocess.check_output(["git",*a],cwd=ROOT)
def require(ok,msg):
    if not ok:raise RuntimeError(msg)
def digest(b):return hashlib.sha256(b).hexdigest()
def main():
    OUT.mkdir(parents=True,exist_ok=True)
    public=[p for p in git("diff","--name-only",BASE,"HEAD").decode().splitlines() if not p.startswith(".github/")]
    require(not public,"R35 must not change public source: "+str(public))
    require(git("status","--porcelain")==b"","dirty working tree")
    plan=ROOT/".github/r22/INDEXING_RELEASE_PLAN.json"
    release=json.loads((ROOT/".github/r31/SEARCH_ADMISSION.json").read_text())
    require(release["indexingAuthority"]=="NOT_GRANTED" and release["googleOwnership"]==release["bingOwnership"]=="UNVERIFIED","unverified authority must remain held")
    subprocess.run(["python3",str(ROOT/".github/r22/seo_qualification.py")],cwd=ROOT,check=True)
    subprocess.run(["python3",str(ROOT/".github/r23/indexing_rehearsal.py")],cwd=ROOT,check=True)
    rehearsal=json.loads(Path("/tmp/r23-index-rehearsal-evidence.json").read_text())
    require(rehearsal["sourceCommit"]==git("rev-parse","HEAD").decode().strip(),"wrong rehearsal source")
    require(rehearsal["planSha256"]==digest(plan.read_bytes()),"plan hash mismatch")
    require(rehearsal["sourceNoindex"]==98 and rehearsal["scratchIndexable"]==91 and rehearsal["scratchHeld"]==7 and rehearsal["scratchSitemapUrls"]==91,"population mismatch")
    require(set(rehearsal["negativeControls"])=={"duplicate","held","canonical","missing"},"negative controls")
    require(rehearsal["liveOrWorkingSourceChanged"] is False,"source mutation")
    for row in rehearsal["proposedPageChanges"]:
        p=row["path"];raw=git("show",BASE+":"+p)
        require(digest(raw)==row["oldSha256"]==digest((ROOT/p).read_bytes()),"baseline mismatch "+p)
        require(raw.count(b'<meta content="noindex, follow" name="robots"/>')==1,"ambiguous meta "+p)
        require(digest(raw.replace(b'<meta content="noindex, follow" name="robots"/>',b'<meta content="index, follow, max-image-preview:large" name="robots"/>',1))==row["proposedSha256"],"candidate mismatch "+p)
    for row in rehearsal["heldPages"]:
        require(digest(git("show",BASE+":"+row["path"]))==row["sha256"]==digest((ROOT/row["path"]).read_bytes()),"held file changed "+row["path"])
    require(set(rehearsal["proposedSitemapSha256"])=={"sitemap.xml","sitemap-core.xml","sitemap-industries.xml","sitemap-occupations.xml"},"sitemap set")
    require(git("status","--porcelain")==b"","working tree changed")
    target={"status":"REVIEW_ONLY_NOT_ACTIVATION_AUTHORITY","deployedPredecessor":BASE,"source":rehearsal["sourceCommit"],"planSha256":rehearsal["planSha256"],"proposedPageChanges":rehearsal["proposedPageChanges"],"heldPages":rehearsal["heldPages"],"proposedSitemapSha256":rehearsal["proposedSitemapSha256"],"googleOwnership":"UNVERIFIED","bingOwnership":"UNVERIFIED","founderIndexingAuthority":"NOT_GRANTED","liveIndexingEnabled":False,"requiredBeforeRelease":["verify Google domain property and Bing site ownership using official account","accept availability disclosures on exact target","bind explicit Founder indexing authority to current accepted source and 91/7 inventory","create separately qualified atomic 91-meta/4-sitemap change; never deploy this evidence","verify actual live HTTP/canonicals/robots/sitemaps before submitting sitemap in authorised accounts"]}
    data=(json.dumps(target,indent=2,sort_keys=True)+"\n").encode();(OUT/"proposed-review-target.json").write_bytes(data)
    (OUT/"proposed-review-target.sha256").write_text(digest(data)+"  proposed-review-target.json\n")
    (OUT/"rehearsal.json").write_text(json.dumps(rehearsal,indent=2)+"\n")
    print("R35_RESULT "+json.dumps({"source":target["source"],"baseline":BASE,"pagesReviewed":98,"proposedMetaChanges":91,"heldPages":7,"proposedSitemaps":4,"reviewTargetSha256":digest(data),"activation":"HOLD","workingTreeChanged":False}),flush=True)
if __name__=="__main__":main()

"""R39 exact source proof. No new rules, no new resources or activation."""
import hashlib,json,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
BASE="5d7826a8af71f2f3ae17843cef69dbe719bd90f2"
def git(*a):return subprocess.check_output(["git",*a],cwd=ROOT)
def require(ok,msg):
    if not ok:raise RuntimeError(msg)
def main():
    m=json.loads((ROOT/".github/r39/IN_PLACE_EDITS.json").read_text())
    require(m["baseline"]==BASE and m["stylesheet"]=="founding-500.css" and len(m["edits"])==2,"edit manifest")
    delta=git("diff","--name-only",BASE,"HEAD").decode().splitlines()
    require([p for p in delta if not p.startswith(".github/")]==["founding-500.css"],"public delta")
    require(all(p=="founding-500.css" or p.startswith(".github/r39/") or p==".github/workflows/r39-registration-spacing.yml" for p in delta),"unapproved file delta")
    require(git("status","--porcelain")==b"","dirty source")
    old=git("show",BASE+":founding-500.css");expected=old
    for r in m["edits"]:
        a,b=r["before"].encode(),r["after"].encode()
        require(expected.count(a)==1,"ambiguous old rule")
        require(a.count(b"{")==b.count(b"{")==1 and a.count(b"}")==b.count(b"}")==1,"new rule")
        require(b"!important" not in b and b"url(" not in b and b"@import" not in b,"new override or resource")
        expected=expected.replace(a,b,1)
    actual=(ROOT/"founding-500.css").read_bytes();require(actual==expected,"extra CSS change")
    for key in (b"{",b"}",b"!important",b"@media",b"@import",b"url("):
        require(old.count(key)==actual.count(key),"inventory change "+str(key))
    require(actual.count(b".f500 .f500-reg-message {")==1 and actual.count(b".f500 .f500-reg-footnote {")==1,"duplicate selector")
    paths=git("ls-tree","-r","--name-only",BASE).decode().splitlines()
    pages=[p for p in paths if p.endswith(".html") and not p.startswith(".github/")]
    require(len(pages)==98,"page inventory")
    for p in pages:
        raw=(ROOT/p).read_bytes()
        require(raw==git("show",BASE+":"+p),"HTML changed")
        require((b"f500-reg-message" in raw)==(p=="founding-500.html"),"unexpected status scope "+p)
        require((b"f500-reg-footnote" in raw)==(p=="founding-500.html"),"unexpected footnote scope "+p)
    require(b"enabled:false" in (ROOT/"founding-registration.js").read_bytes(),"registration hold")
    require(b"connectWithConsent(){return false;}" in (ROOT/"telemetry.js").read_bytes(),"telemetry hold")
    report={"source":git("rev-parse","HEAD").decode().strip(),"baseline":BASE,"publicDelta":["founding-500.css"],"rulesEdited":2,"blocksBefore":old.count(b"{"),"blocksAfter":actual.count(b"{"),"newRules":0,"newImportant":0,"newMediaQueries":0,"newDependencies":0,"bytesDelta":len(actual)-len(old),"cssSha256":hashlib.sha256(actual).hexdigest(),"affectedPages":["founding-500.html"],"htmlPreserved":98}
    Path("/tmp/r39-source.json").write_text(json.dumps(report,indent=2)+"\n");print("R39_SOURCE_RESULT "+json.dumps(report),flush=True)
if __name__=="__main__":main()

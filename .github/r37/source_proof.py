"""R37 clean-CSS source proof. Only exact existing rule edits are permitted."""
import json,re,subprocess,hashlib
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
BASE="57ee4212ca03b31ba7472ce440fdd0c74e21030d"
def git(*a):return subprocess.check_output(["git",*a],cwd=ROOT)
def require(ok,msg):
    if not ok:raise RuntimeError(msg)
def main():
    p=ROOT/".github/r37/IN_PLACE_EDITS.json";m=json.loads(p.read_text())
    require(m["baseline"]==BASE and len(m["edits"])==16,"edit inventory")
    delta=[p for p in git("diff","--name-only",BASE,"HEAD").decode().splitlines() if not p.startswith(".github/")]
    require(delta==["founding-500.css","styles.css"],"unexpected public delta "+str(delta))
    summaries=[]
    for path in delta:
        before=git("show",BASE+":"+path);expected=before
        changes=[e for e in m["edits"] if e["path"]==path]
        for e in changes:
            a=e["before"].encode();b=e["after"].encode()
            require(expected.count(a)==1,"ambiguous existing rule "+e["selectorBefore"])
            require(a.count(b"{")==b.count(b"{")==1 and a.count(b"}")==b.count(b"}")==1,"new rule block")
            require(not (b"!important" in b or b"url(" in b or b"@import" in b),"new override or resource")
            expected=expected.replace(a,b,1)
        actual=(ROOT/path).read_bytes()
        require(actual==expected,"unapproved CSS change "+path)
        for key in (b"{",b"}",b"!important",b"@media",b"@import",b"url("):
            require(before.count(key)==actual.count(key),"rule/authority/resource inventory changed "+str(key))
        summaries.append({"path":path,"edits":len(changes),"blocksBefore":before.count(b"{"),"blocksAfter":actual.count(b"{"),"bytesBefore":len(before),"bytesAfter":len(actual),"sha256":hashlib.sha256(actual).hexdigest()})
    f=(ROOT/"founding-500.css").read_text()
    require(f.count(".f500 .f500-registration-hero-note {")==2,"base/mobile selector count")
    require(f.count("\n.f500-registration-hero-note {")==0,"obsolete unscoped note")
    require("margin: 12px 0 0;" in f,"gap absent")
    require(b"enabled:false" in (ROOT/"founding-registration.js").read_bytes(),"registration hold")
    require(b"connectWithConsent(){return false;}" in (ROOT/"telemetry.js").read_bytes(),"telemetry hold")
    require(git("status","--porcelain")==b"","source mutation")
    r={"source":git("rev-parse","HEAD").decode().strip(),"baseline":BASE,"publicDelta":delta,"canonicalRuleEdits":16,"newRules":0,"newImportant":0,"newMediaQueries":0,"newExternalDependencies":0,"stylesheets":summaries}
    Path("/tmp/r37-source.json").write_text(json.dumps(r,indent=2)+"\n");print("R37_SOURCE_RESULT "+json.dumps(r),flush=True)
if __name__=="__main__":main()

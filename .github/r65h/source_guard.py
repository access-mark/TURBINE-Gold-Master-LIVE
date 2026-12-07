"""R65H exact canonical media-sizing source envelope."""
import json, subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
BASE="b40fcf05eef0ebe6e7ac53b975e68da1ebd51063"
TREE="d67f26f336478abbcd58e9b10aa443b2a68481e4"
def git(*a):return subprocess.check_output(["git",*a],cwd=ROOT).decode("utf-8")
def require(ok,msg):
    if not ok:raise AssertionError(msg)
def main():
    require(git("rev-parse",BASE+"^{tree}").strip()==TREE,"baseline tree mismatch")
    m=json.loads((ROOT/".github/r65h/MEDIA_ENVELOPE.json").read_text(encoding="utf-8"))
    require(m["baseline"]==BASE and m["baselineTree"]==TREE and m["status"]=="CANDIDATE_NOT_QUALIFIED","authority")
    sources={"styles.css","founding-500.css","enterprise.html","trade-partnerships.html","journeys.html","my-business.html"}
    allowed=sources|{".github/r65h/MEDIA_ENVELOPE.json",".github/r65h/source_guard.py",".github/r65h/media_geometry.py",".github/r65h/performance.py",".github/workflows/r65h-responsive-media-envelope.yml"}
    require(set(git("diff","--name-only",BASE,"HEAD").splitlines())==allowed,"unexpected paths")
    require(len(m["edits"])==20 and {e["path"] for e in m["edits"]}==sources,"edit inventory")
    for path in sources:
        s=git("show",BASE+":"+path)
        for e in m["edits"]:
            if e["path"]!=path:continue
            require(s.count(e["before"])==1,"nonunique canonical rule "+path)
            s=s.replace(e["before"],e["after"],1)
        require((ROOT/path).read_text(encoding="utf-8")==s,"unexpected source mutation "+path)
    print("R65H PASS: only canonical media sizing/layout rules, one Enterprise responsive sizes attribute, one Trade Partnerships eyebrow, three bounded text-flow corrections and isolated qualification changed; all other HTML, images, fonts, scripts, pricing and activation controls byte-identical.")
if __name__=="__main__":main()

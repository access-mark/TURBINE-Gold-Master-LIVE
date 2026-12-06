"""Exact R65E narrative-only guard, preserving the restored GOLD Satin source."""
from pathlib import Path
import json, subprocess
from html.parser import HTMLParser
ROOT=Path(__file__).resolve().parents[2]
BASE="44aa1f46d281160ea131e961e755740aa06a7ee3"
TREE="c21550b69c80db32efa2d7e552907ee6154f05a4"
def git(*a):return subprocess.check_output(["git",*a],cwd=ROOT).decode("utf-8")
def require(ok,msg):
    if not ok:raise AssertionError(msg)
class Structure(HTMLParser):
    def __init__(self,s):
        super().__init__(convert_charrefs=False);self.events=[];self.feed(s);self.close()
    def handle_starttag(self,t,a):self.events.append(("start",t,a))
    def handle_startendtag(self,t,a):self.events.append(("empty",t,a))
    def handle_endtag(self,t):self.events.append(("end",t))
    def handle_comment(self,s):self.events.append(("comment",s))
def main():
    require(git("rev-parse",BASE+"^{tree}").strip()==TREE,"rollback tree mismatch")
    m=json.loads((ROOT/".github/r65e/NARRATIVE_EDITS.json").read_text(encoding="utf-8"))
    require(m["baseline"]==BASE and m["baselineTree"]==TREE and m["status"]=="CANDIDATE_NOT_QUALIFIED","authority")
    pages={"index.html","adoption.html","getting-started.html","guide.html","journeys.html","migration.html","my-business.html","commercial-adoption.html"}
    require(len(m["edits"])==9 and {e["path"] for e in m["edits"]}==pages,"scope")
    allowed=pages|{".github/r65e/NARRATIVE_EDITS.json",".github/r65e/source_guard.py",".github/workflows/r65e-adoption-narrative.yml"}
    require(set(git("diff","--name-only",BASE,"HEAD").splitlines())==allowed,"unexpected paths")
    for page in pages:
        old=git("show",BASE+":"+page)
        head,sep,body=old.partition("<main")
        require(sep=="<main","main missing")
        result=body
        for e in m["edits"]:
            if e["path"]!=page:continue
            require(result.count(e["before"])==1 and all("<" not in e[k] and ">" not in e[k] for k in ("before","after")),"nonunique or markup edit "+page)
            result=result.replace(e["before"],e["after"],1)
        candidate=(ROOT/page).read_text(encoding="utf-8")
        require(candidate==head+sep+result,"unexpected content "+page)
        require(Structure(old).events==Structure(candidate).events,"markup or attribute mutation "+page)
    print("R65E source PASS: 9 exact visible-text replacements across 8 pages; metadata, markup, assets, CSS, scripts, prices, links and holds otherwise byte-identical.")
if __name__=="__main__":main()

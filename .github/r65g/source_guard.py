"""Exact R65G three-chain convergence guard."""
from pathlib import Path
from html.parser import HTMLParser
import json, subprocess
from collections import Counter
ROOT=Path(__file__).resolve().parents[2]
BASE="5bb1fec1d2626cf816204535af2059b6247b440c"
TREE="aeb7dd3b8321d6972f975e4d0ece3c03e1e3c6a8"
def git(*a):return subprocess.check_output(["git",*a],cwd=ROOT).decode("utf-8")
def require(ok,msg):
    if not ok:raise AssertionError(msg)
class Inventory(HTMLParser):
    def __init__(self,s):
        super().__init__(convert_charrefs=True);self.protected=[];self.links=[];self.feed(s);self.close()
    def handle_starttag(self,t,a):
        if t in ("form","input","select","option","textarea","button","img","script","link","meta","source","iframe") or any(k.startswith("data-") for k,v in a):self.protected.append((t,tuple(a)))
        if t=="a":self.links.append(dict(a).get("href"))
    handle_startendtag=handle_starttag
def main():
    require(git("rev-parse",BASE+"^{tree}").strip()==TREE,"baseline tree")
    m=json.loads((ROOT/".github/r65g/ACQUISITION_EDITS.json").read_text(encoding="utf-8"))
    require(m["baseline"]==BASE and m["baselineTree"]==TREE and m["status"]=="CANDIDATE_NOT_QUALIFIED","authority")
    pages=set(["index.html","founding-500.html","about.html","getting-started.html","commercial-adoption.html","trade-partnerships.html","pricing.html","trial.html","faq.html"])
    require(len(m["edits"])==20 and {e["path"] for e in m["edits"]}==pages,"exact edit inventory")
    allowed=pages|{".github/r65g/ACQUISITION_EDITS.json",".github/r65g/source_guard.py",".github/r65g/performance.py",".github/workflows/r65g-three-acquisition-chains.yml"}
    require(set(git("diff","--name-only",BASE,"HEAD").splitlines())==allowed,"unexpected paths")
    for p in sorted(pages):
        old=git("show",BASE+":"+p)
        head,sep,s=old.partition("<main");require(sep=="<main","missing main")
        for e in m["edits"]:
            if e["path"]==p:
                require(s.count(e["before"])==1,"nonunique edit "+p)
                s=s.replace(e["before"],e["after"],1)
        candidate=(ROOT/p).read_text(encoding="utf-8")
        require(candidate==head+sep+s,"unexpected content "+p)
        a,b=Inventory(old),Inventory(candidate)
        require(a.protected==b.protected,"protected element or attribute changed "+p)
        require(not (Counter(a.links)-Counter(b.links)),"existing link removed "+p)
        require(set(b.links)-set(a.links)<= {"pricing.html","founding-500.html","trade-partnerships.html","getting-started.html#sponsored-start","trial.html#request"},"unexpected destination "+p)
    index=(ROOT/"index.html").read_text(encoding="utf-8")
    require("id=\"three-acquisition-chains\"" in index and "All three routes are previews." in index,"homepage routes")
    f=(ROOT/"founding-500.html").read_text(encoding="utf-8")
    require("Beta participation is not a paid subscription" in f and "closed-beta testing and pre-adoption programme" in f,"founding purpose")
    print("R65G PASS: exact founder-approved three-chain narrative; all original links, metadata, forms, asset delivery, CSS, JS, pricing and activation safeguards preserved.")
if __name__=="__main__":main()

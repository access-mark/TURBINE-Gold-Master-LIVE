"""Exact R65F scope: bounded homepage reorder/addition and ten visible-text edits."""
from pathlib import Path
import json, subprocess
from html.parser import HTMLParser
from collections import Counter
ROOT=Path(__file__).resolve().parents[2]
BASE="82bd03779e2925978c7c674fa65677165a7fdc01"
def git(*a):return subprocess.check_output(["git",*a],cwd=ROOT).decode("utf-8")
def require(ok,msg):
    if not ok:raise AssertionError(msg)
class Tags(HTMLParser):
    def __init__(self,s):
        super().__init__(convert_charrefs=False);self.events=[];self.feed(s);self.close()
    def handle_starttag(self,t,a):self.events.append(("start",t,tuple(a)))
    def handle_startendtag(self,t,a):self.events.append(("empty",t,tuple(a)))
    def handle_endtag(self,t):self.events.append(("end",t))
    def handle_comment(self,s):self.events.append(("comment",s))
def main():
    m=json.loads((ROOT/".github/r65f/DECISION_JOURNEY.json").read_text(encoding="utf-8"))
    require(m["baseline"]==BASE and m["status"]=="CANDIDATE_NOT_QUALIFIED","authority")
    pages={"index.html","marketing.html","website-studio.html","search-and-seo.html","digital-advertising.html","social-marketing.html","marketing-automation.html","marketing-intelligence.html"}
    require(len(m["edits"])==10 and {e["path"] for e in m["edits"]}==pages,"edit inventory")
    require(set(git("diff","--name-only",BASE,"HEAD").splitlines())==pages|{".github/r65f/DECISION_JOURNEY.json",".github/r65f/source_guard.py",".github/workflows/r65f-customer-decision-journey.yml"},"unexpected paths")
    for path in sorted(pages):
        old=git("show",BASE+":"+path)
        head,sep,body=old.partition("<main");require(sep=="<main","missing main")
        s=body
        for e in m["edits"]:
            if e["path"]!=path:continue
            require(s.count(e["before"])==1 and all("<" not in e[k] and ">" not in e[k] for k in ("before","after")),"unexpected markup or text")
            s=s.replace(e["before"],e["after"],1)
        if path=="index.html":
            a=m["anchors"];require(len(a)==6 and all(s.count(x)==1 for x in a),"unique section anchors")
            ix=[s.index(x) for x in a];require(ix==sorted(ix),"baseline order")
            chunks=[s[ix[i]:ix[i+1]] for i in range(5)]
            require(all(x.rstrip().endswith("</section>") for x in chunks),"section boundaries")
            require(m["order"]==[1,0,4,2,3],"approved candidate order")
            d=m["decision"]
            require(d.startswith('<section class="section" id="visitor-decision-guide"') and d.endswith("</section>"),"bounded addition")
            s=s[:ix[0]]+chunks[1]+chunks[0]+chunks[4]+d+chunks[2]+chunks[3]+s[ix[5]:]
        candidate=(ROOT/path).read_text(encoding="utf-8")
        require(candidate==head+sep+s,"unexpected page content "+path)
        if path=="index.html":
            require(Counter(Tags(candidate).events)==Counter(Tags(old).events)+Counter(Tags(m["decision"]).events),"existing markup or attributes changed")
        else:require(Tags(candidate).events==Tags(old).events,"existing markup changed")
    print("R65F PASS: original homepage sections retained; new decision guide; ten exact text changes; no CSS, JS, assets, price, metadata, existing link or activation changes.")
if __name__=="__main__":main()

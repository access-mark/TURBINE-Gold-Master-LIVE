"""Read-only R21 source acceptance checks."""
import json
from pathlib import Path
from html.parser import HTMLParser
from urllib.parse import urlsplit, unquote

ROOT=Path(__file__).resolve().parents[2]
class Doc(HTMLParser):
    def __init__(self,text):
        super().__init__(convert_charrefs=True)
        self.ids=[];self.links=[];self.robots=[];self.canon=[];self.h1=0
        self.feed(text)
    def handle_starttag(self,t,attrs):
        a=dict(attrs)
        if a.get("id"): self.ids.append(a["id"])
        if t=="h1":self.h1+=1
        if t=="a" and "href" in a:self.links.append(a["href"])
        if t=="meta" and a.get("name")=="robots":self.robots.append(a.get("content",""))
        if t=="link" and a.get("rel")=="canonical":self.canon.append(a.get("href"))
    handle_startendtag=handle_starttag

def main():
    pages={p.relative_to(ROOT).as_posix():Doc(p.read_text(encoding="utf-8")) for p in ROOT.rglob("*.html") if not any(x.startswith(".") for x in p.relative_to(ROOT).parts)}
    assert len(pages)==98,len(pages)
    policy=json.loads((ROOT/".github/r20/INDEXING_POLICY_PROPOSED.json").read_text())
    intent=json.loads((ROOT/".github/r21/SEARCH_INTENT_REGISTER.json").read_text())
    assert set(pages)=={p["path"] for p in policy["policy"]}=={p["path"] for p in intent["pages"]}
    assert len({p["primaryQueryHypothesis"] for p in intent["pages"]})==98
    issues=[];link_count=0;industry=0;core=0
    for p,d in pages.items():
        if d.robots!=["noindex, follow"]:issues.append([p,"robots",d.robots])
        if d.h1!=1:issues.append([p,"h1",d.h1])
        if len(set(d.ids))!=len(d.ids):issues.append([p,"duplicate ids"])
        if p.startswith("industry-"):
            industry+=1
            if "evaluation-check" not in d.ids:issues.append([p,"missing sector evaluation"])
        if "buyer-evaluation" in d.ids:core+=1
        for href in d.links:
            u=urlsplit(href)
            if u.scheme or u.netloc:continue
            if not u.path:target=p
            else:
                target_path=(ROOT / unquote(u.path.lstrip("/"))) if u.path.startswith("/") else (ROOT / p).parent / unquote(u.path)
                try:target=target_path.resolve().relative_to(ROOT).as_posix()
                except ValueError:issues.append([p,"out of root",href]);continue
                if (ROOT/target).is_dir():target=target.rstrip("/")+"/index.html" if target!="." else "index.html"
            link_count+=1
            if not (ROOT/target).is_file():issues.append([p,"missing local target",href]);continue
            if u.fragment and target in pages and unquote(u.fragment) not in pages[target].ids:issues.append([p,"missing fragment",href])
    assert industry==16 and core==7,(industry,core)
    assert "enabled:false" in (ROOT/"founding-registration.js").read_text()
    print("R21_STATIC_RESULT "+json.dumps({"pages":len(pages),"industryEvaluation":industry,"coreEvaluation":core,"localLinks":link_count,"issues":issues},ensure_ascii=True),flush=True)
    if issues:raise SystemExit(1)
if __name__=="__main__":main()

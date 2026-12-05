"""R23: construct a proposed index-enabled site in a temporary directory ONLY.
This script cannot deploy, commit, submit a sitemap, or change the working tree.
"""
from collections import Counter
from copy import deepcopy
from hashlib import sha256
from html.parser import HTMLParser
from pathlib import Path
import json
import re
import subprocess
import tempfile
import xml.etree.ElementTree as ET

ROOT=Path(__file__).resolve().parents[2]
PLAN=ROOT/".github/r22/INDEXING_RELEASE_PLAN.json"
ORIGIN="https://www.turbine-os.com"
NS="http://www.sitemaps.org/schemas/sitemap/0.9"
ET.register_namespace("",NS)
GROUPS={"core":46,"industries":16,"occupations":29}
HELD={"404.html","contact.html","founding-500.html","occupation.html","privacy.html","terms.html","trial.html"}
TAG=b'<meta content="noindex, follow" name="robots"/>'
REPLACEMENT=b'<meta content="index, follow, max-image-preview:large" name="robots"/>'
def digest(b):return sha256(b).hexdigest()

class Head(HTMLParser):
    def __init__(self,b):
        super().__init__(convert_charrefs=True)
        self.robots=[];self.canonical=[];self.title=[];self.in_title=False
        self.feed(b.decode("utf-8"));self.close()
    def handle_starttag(self,t,attrs):
        a=dict(attrs)
        if t=="meta" and a.get("name","").lower()=="robots":self.robots.append(a.get("content",""))
        if t=="link" and a.get("rel")=="canonical":self.canonical.append(a.get("href"))
        if t=="title":self.in_title=True
    handle_startendtag=handle_starttag
    def handle_endtag(self,t):
        if t=="title":self.in_title=False
    def handle_data(self,d):
        if self.in_title:self.title.append(d)

def url(p):return ORIGIN+("/" if p=="index.html" else "/"+p)
def require(cond,msg):
    if not cond:raise ValueError(msg)

def validate(plan,pages):
    require(plan["status"]=="PROPOSED_ONLY_DO_NOT_APPLY","unexpected plan authority")
    require(set(plan["groups"])==set(GROUPS),"incorrect groups")
    allowed={}
    for g,n in GROUPS.items():
        require(len(plan["groups"][g])==n,"incorrect "+g+" count")
        for e in plan["groups"][g]:
            p=e["path"]
            require(p in pages and p not in HELD and p not in allowed,"invalid or repeated path "+p)
            expected="occupations" if p.startswith("roles/") else "industries" if re.fullmatch(r"industry-\d\d\.html",p) else "core"
            require(g==expected and e["url"]==url(p),"incorrect group or canonical "+p)
            allowed[p]=g
    held=[e["path"] for e in plan["held"]]
    require(set(held)==HELD and len(held)==7,"incorrect held population")
    require(len(allowed)==91 and set(allowed)|HELD==set(pages),"incomplete page partition")
    return allowed

def xml_bytes(root):
    return ET.tostring(root,encoding="utf-8",xml_declaration=True)+b"\n"

def main():
    source={p.relative_to(ROOT).as_posix():p.read_bytes() for p in ROOT.rglob("*.html") if not any(x.startswith(".") for x in p.relative_to(ROOT).parts)}
    require(len(source)==98,"incorrect page inventory")
    raw=PLAN.read_bytes()
    plan=json.loads(raw)
    allowed=validate(plan,source)
    negative=[]
    for test in ("duplicate","held","canonical","missing"):
        p=deepcopy(plan)
        if test=="duplicate":p["groups"]["core"][1]=p["groups"]["core"][0].copy()
        elif test=="held":p["groups"]["core"][0]={"path":"trial.html","url":url("trial.html")}
        elif test=="canonical":p["groups"]["core"][0]["url"]="https://example.invalid/"
        else:p["held"].pop()
        try:validate(p,source)
        except ValueError:negative.append(test)
        else:raise ValueError("negative control accepted: "+test)
    changed=[];unchanged=[]
    with tempfile.TemporaryDirectory(prefix="r23-index-rehearsal-") as td:
        stage=Path(td)
        for p,b in sorted(source.items()):
            h=Head(b)
            canonical=url("occupations.html") if p=="occupation.html" else url(p)
            require(h.canonical==[canonical] and h.robots==["noindex, follow"],"source head mismatch "+p)
            require(b.count(TAG)==1,"ambiguous robots tag "+p)
            if p in allowed:
                n=b.replace(TAG,REPLACEMENT,1)
                require(n.replace(REPLACEMENT,TAG,1)==b,"unexpected page modification "+p)
                require(Head(n).robots==["index, follow, max-image-preview:large"],"candidate robots mismatch "+p)
                changed.append({"path":p,"oldSha256":digest(b),"proposedSha256":digest(n)})
            else:
                n=b
                unchanged.append({"path":p,"sha256":digest(b)})
            q=stage/p;q.parent.mkdir(parents=True,exist_ok=True);q.write_bytes(n)
        idx=ET.Element("{"+NS+"}sitemapindex")
        proposed_sitemaps={}
        for group in GROUPS:
            filename="sitemap-"+group+".xml"
            root=ET.Element("{"+NS+"}urlset")
            for p in sorted(k for k,v in allowed.items() if v==group):
                e=ET.SubElement(root,"{"+NS+"}url");ET.SubElement(e,"{"+NS+"}loc").text=url(p)
            data=xml_bytes(root);(stage/filename).write_bytes(data)
            proposed_sitemaps[filename]=digest(data)
            e=ET.SubElement(idx,"{"+NS+"}sitemap");ET.SubElement(e,"{"+NS+"}loc").text=ORIGIN+"/"+filename
        data=xml_bytes(idx);(stage/"sitemap.xml").write_bytes(data)
        proposed_sitemaps["sitemap.xml"]=digest(data)
        locs=[]
        for group,n in GROUPS.items():
            root=ET.parse(stage/("sitemap-"+group+".xml")).getroot()
            actual=[x.text for x in root.findall("{"+NS+"}url/{"+NS+"}loc")]
            require(len(actual)==n,"sitemap count mismatch")
            locs+=actual
        require(len(locs)==91 and len(set(locs))==91 and set(locs)=={url(p) for p in allowed},"sitemap population mismatch")
        require(not set(locs)&{url(p) for p in HELD},"held URL in candidate sitemap")
        for p,b in source.items():
            if p in HELD:require((stage/p).read_bytes()==b,"held file changed")
        require(len(changed)==91 and len(unchanged)==7,"incorrect changed page count")
        require(b"enabled:false" in (ROOT/"founding-registration.js").read_bytes(),"registration hold missing")
        # Prove no source HTML or original sitemap has been changed.
        require(all((ROOT/p).read_bytes()==b for p,b in source.items()),"working source changed")
    require(subprocess.check_output(["git","status","--porcelain"],cwd=ROOT,text=True).strip()=="","working tree changed")
    report={"disposition":"REHEARSAL_ONLY","sourceCommit":subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT,text=True).strip(),"planSha256":digest(raw),"sourceNoindex":98,"scratchIndexable":91,"scratchHeld":7,"scratchSitemapUrls":91,"scratchSitemapGroups":GROUPS,"negativeControls":negative,"liveOrWorkingSourceChanged":False,"proposedPageChanges":changed,"heldPages":unchanged,"proposedSitemapSha256":proposed_sitemaps,"approval":"NOT GRANTED; rehearsal output is not an activation command or deployment package"}
    print("R23_REHEARSAL_RESULT "+json.dumps({k:v for k,v in report.items() if k not in ("proposedPageChanges","heldPages")}),flush=True)
    Path("/tmp/r23-index-rehearsal-evidence.json").write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
if __name__=="__main__":main()

"""R40/R41 exact public-content boundary, metadata and markup invariance."""
import argparse,json,subprocess,hashlib
from pathlib import Path
from html.parser import HTMLParser
ROOT=Path(__file__).resolve().parents[2]
BASE="22cc798e2f26e387a2b520c2d2469642a55349ba"
def git(*a):return subprocess.check_output(["git",*a],cwd=ROOT)
def require(ok,msg):
    if not ok:raise RuntimeError(msg)
class Structure(HTMLParser):
    def __init__(self,raw):
        super().__init__(convert_charrefs=False);self.events=[];self.protected=[];self.special=None;self.feed(raw.decode("utf-8"));self.close()
    def handle_starttag(self,t,attrs):
        self.events.append(("start",t,attrs))
        if t in ("script","style","title","head"):self.special=t
    def handle_startendtag(self,t,attrs):self.events.append(("void",t,attrs))
    def handle_endtag(self,t):
        self.events.append(("end",t))
        if self.special==t:self.special=None
    def handle_data(self,d):
        if self.special:self.protected.append((self.special,d))
    def handle_comment(self,d):self.events.append(("comment",d))
    def handle_decl(self,d):self.events.append(("decl",d))
def run(final=False):
    names=["r40"]+(["r41"] if final else [])
    edits=[]
    for name in names:
        m=json.loads((ROOT/(".github/"+name+"/CONTENT_EDITS.json")).read_text())
        require(m["baseline"]==BASE,"baseline identity "+name)
        edits+=m["edits"]
    allowed=sorted({e["path"] for e in edits})
    expected_paths=["about.html","index.html","my-business.html","startups.html"]+(["contact.html","privacy.html","terms.html"] if final else [])
    require(allowed==sorted(expected_paths),"unexpected page scope")
    delta=git("diff","--name-only",BASE,"HEAD").decode().splitlines()
    require(sorted(p for p in delta if not p.startswith(".github/"))==allowed,"public delta")
    require(all(p in allowed or any(p.startswith(".github/"+name+"/") or p.startswith(".github/workflows/"+name+"-") for name in names) for p in delta),"qualification scope")
    require(git("status","--porcelain")==b"","dirty tree")
    receipts=[]
    for p in allowed:
        old=git("show",BASE+":"+p);expected=old
        for e in edits:
            if e["path"]!=p:continue
            a,b=e["before"].encode(),e["after"].encode()
            require(expected.count(a)==1,"ambiguous edit "+p)
            expected=expected.replace(a,b,1)
        now=(ROOT/p).read_bytes()
        require(expected==now,"unapproved edit "+p)
        s,t=Structure(old),Structure(now)
        require(s.events==t.events and s.protected==t.protected,"markup, attributes or protected head/script/style changed "+p)
        require(now.split(b"</head>",1)[0]==old.split(b"</head>",1)[0],"head changed "+p)
        receipts.append({"path":p,"before":hashlib.sha256(old).hexdigest(),"after":hashlib.sha256(now).hexdigest()})
    require(b"Object.freeze({enabled:false,apiBase:'',privacyNoticeVersion:''})" in (ROOT/"founding-registration.js").read_bytes(),"registration hold")
    require(b"connectWithConsent(){return false;}" in (ROOT/"telemetry.js").read_bytes(),"analytics hold")
    pages=[p for p in git("ls-tree","-r","--name-only",BASE).decode().splitlines() if p.endswith(".html") and not p.startswith(".github/")]
    require(len(pages)==98,"page population")
    require(all((ROOT/p).read_bytes().count(b'content="noindex, follow" name="robots"')==1 for p in pages),"indexing hold")
    r={"source":git("rev-parse","HEAD").decode().strip(),"baseline":BASE,"changedPublicPages":allowed,"textEdits":len(edits),"unchangedOtherPublicFiles":True,"unchangedMarkupAndAttributes":True,"cssChanges":0,"javascriptChanges":0,"newExternalResources":0,"noindexPages":98,"registration":"HOLD","analytics":"HOLD","receipts":receipts}
    Path("/tmp/r40-r41-source.json").write_text(json.dumps(r,indent=2)+"\n");print("R40_R41_SOURCE_RESULT "+json.dumps(r),flush=True)
if __name__=="__main__":
    a=argparse.ArgumentParser();a.add_argument("--final",action="store_true");run(a.parse_args().final)

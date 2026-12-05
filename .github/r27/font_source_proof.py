"""R27P1: exact preload-only release proof against deployed R28; original proof retained in Git history."""
from pathlib import Path
import hashlib
import json
import re
import subprocess
ROOT=Path(__file__).resolve().parents[2]
BASE="79aa073de73838115a6453c9982aef2e983c896d"
PRE1=b'<link href="https://fonts.googleapis.com" rel="preconnect"/>'
PRE2=b'<link crossorigin="anonymous" href="https://fonts.gstatic.com" rel="preconnect"/>'
FONT=b'<link as="style" href="https://fonts.googleapis.com/css2?family=DM+Sans:wght@300;400;500;600&amp;display=swap" rel="preload"/>'
IMPORT=b'@import url("https://fonts.googleapis.com/css2?family=DM+Sans:wght@300;400;500;600&display=swap");\n'
def require(v,m):
    if not v:raise ValueError(m)
def old(path):return subprocess.check_output(["git","show",BASE+":"+path],cwd=ROOT)
def digest(b):return hashlib.sha256(b).hexdigest()
def main():
    pages=sorted(p.relative_to(ROOT).as_posix() for p in ROOT.rglob("*.html") if not any(s.startswith(".") for s in p.relative_to(ROOT).parts))
    require(len(pages)==98,"inventory mismatch")
    diff=subprocess.check_output(["git","diff","--name-only",BASE,"HEAD"],cwd=ROOT,text=True).splitlines()
    require(set(p for p in diff if not p.startswith(".github/"))==set(pages),"unexpected public source modifications")
    css=old("styles.css")
    require(css.count(IMPORT)==1 and (ROOT/"styles.css").read_bytes()==css,"original font import and R28 CSS must be identical")
    receipts=[]
    for p in pages:
        b=old(p);n=(ROOT/p).read_bytes()
        h,sep,body=b.partition(b"</head>")
        require(sep and h.count(PRE1)==1 and h.count(PRE2)==1 and FONT not in h,"unexpected predecessor head "+p)
        h=h.replace(PRE1,b"",1).replace(PRE2,b"",1)
        pat=rb'<link href="((?:\.\./|/)?styles\.css)" rel="stylesheet"/>'
        matches=list(re.finditer(pat,h))
        require(len(matches)==1,"shared stylesheet mismatch "+p)
        href=matches[0].group(1).decode("ascii")
        target=ROOT/href.lstrip("/") if href.startswith("/") else (ROOT/p).parent/href
        require(target.resolve()==(ROOT/"styles.css").resolve(),"incorrect stylesheet resolution "+p)
        expected=re.sub(pat,lambda m:PRE1+PRE2+FONT+m.group(0),h,count=1)+sep+body
        require(n==expected,"not identical to R27P1 preload-only transform "+p)
        require(n.count(b'<meta content="noindex, follow" name="robots"/>')==1,"indexing hold missing "+p)
        receipts.append({"path":p,"before":digest(b),"after":digest(n),"bodySha256":digest(body)})
    require((ROOT/"site.js").read_bytes()==old("site.js"),"R28 navigation JS changed")
    require(b"enabled:false" in (ROOT/"founding-registration.js").read_bytes(),"registration hold missing")
    r={"baseline":BASE,"source":subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT,text=True).strip(),"pages":98,"exactPreloadOnlyTransform":98,"unchangedBodies":98,"noindexPreserved":98,"cssImportPreserved":True,"r28CssAndJsPreserved":True,"otherPublicChanges":0,"receipts":receipts}
    Path("/tmp/r27-font-proof.json").write_text(json.dumps(r,indent=2)+"\n")
    print("R27_SOURCE_RESULT "+json.dumps({k:v for k,v in r.items() if k!="receipts"}),flush=True)
if __name__=="__main__":main()

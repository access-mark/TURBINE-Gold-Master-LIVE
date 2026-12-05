"""R46: prove exact native enterprise integration and all retained authority boundaries."""
import json,re,subprocess,hashlib
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
BASE="0b03693a5db5b99c8b7e71606f6e460ced9f2cd5"
STAGE="573fa8ab51d07c43a48aa4a15f4b10041cef9013"
LIVE="ea7446c41467abf5a05570c72bee23d6daf24dfc"
def git(*args):return subprocess.check_output(["git",*args],cwd=ROOT)
def require(v,m):
    if not v:raise RuntimeError(m)
def names(ref):return set(git("ls-tree","-r","--name-only",ref).decode().splitlines())
def read(ref,p):return git("show",ref+":"+p)
def digest(b):return hashlib.sha256(b).hexdigest()
def nav(raw,path):
    s=raw.decode("utf-8")
    prefix="../" if path.startswith("roles/") else "/" if path=="404.html" else ""
    link=f'<a href="{prefix}enterprise.html">Large enterprise</a>'
    def one(pattern,fn):
        nonlocal s
        require(len(list(re.finditer(pattern,s)))==1,"shared nav cardinality "+path+" "+pattern)
        s=re.sub(pattern,fn,s,count=1)
    one(r'(<div class="r5-product-bottom">[\s\S]*?)(</div>)',lambda m:m[1]+link+m[2])
    for label in ("Mobile navigation","Website navigation"):
        def add(m):
            require(m[2].count("Startups</a>")==1,"startup navigation "+path)
            return m[1]+m[2].replace("Startups</a>","Startups</a>"+link,1)+m[3]
        one(r'(<nav aria-label="'+label+r'"[^>]*>)([\s\S]*?)(</nav>)',add)
    def guide(m):
        pattern=r'<a href="[^"]*my-business\.html\?stage=enterprise"><strong>[^<]*</strong><span>[^<]*</span></a>'
        require(len(re.findall(pattern,m[2]))==1,"guide enterprise route "+path)
        new=f'<a href="{prefix}enterprise.html"><strong>I lead a large enterprise</strong><span>Connect entities, teams and decisions</span></a>'
        return m[1]+re.sub(pattern,new,m[2],count=1)+m[3]
    one(r'(<nav aria-label="Choose your guided route"[^>]*>)([\s\S]*?)(</nav>)',guide)
    def footer(m):
        require(m[1].count("TURBINE for startups</a>")==1,"footer startup "+path)
        return m[1].replace("TURBINE for startups</a>",f'TURBINE for startups</a><a href="{prefix}enterprise.html">TURBINE for enterprise</a>',1)+m[2]
    one(r'(<footer\b[\s\S]*?)(</footer>)',footer)
    return s.encode("utf-8")
def main():
    for ref in (BASE,LIVE,STAGE):require(subprocess.run(["git","merge-base","--is-ancestor",ref,"HEAD"],cwd=ROOT).returncode==0,"ancestry "+ref)
    old=names(BASE);staged=names(STAGE);now=names("HEAD")
    require(staged==old|{"enterprise.html"},"staging population")
    require(old<=now,"historical source removed")
    require(all(p=="enterprise.html" or p.startswith(".github/r46/") or p==".github/workflows/r46-enterprise.yml" for p in now-old),"unexpected new file")
    pages=sorted(p for p in old if p.endswith(".html") and not p.startswith(".github/"))
    require(len(pages)==98,"baseline HTML population")
    edits=[]
    for letter in "ABCD":
        m=json.loads((ROOT/f".github/r46/CONTENT_EDITS_{letter}.json").read_text())
        require(m["staging"]==STAGE,"edit manifest staging")
        edits+=m["edits"]
    require(len(edits)==58,"exact edit count")
    deep=sorted(set(e["path"] for e in edits))
    require(len(deep)==22 and set(p for p in deep if not p.endswith(".html"))=={"business-journey.js","telemetry.js"},"contextual edit population")
    receipts=[]
    for p in sorted(staged):
        orig=read(BASE,p) if p in old else None
        expected_stage=nav(orig,p) if p in pages else orig
        actual_stage=read(STAGE,p)
        if p!="enterprise.html":require(expected_stage==actual_stage,"staged source unexpected change "+p)
        expected=actual_stage
        for e in edits:
            if e["path"]!=p:continue
            a,b=e["before"].encode(),e["after"].encode()
            require(expected.count(a)==1,"ambiguous content edit "+p)
            expected=expected.replace(a,b,1)
        actual=(ROOT/p).read_bytes()
        require(actual==expected,"candidate unexpected change "+p)
        if p.endswith(".html") and not p.startswith(".github/"):
            require(actual.count(b'<meta content="noindex, follow" name="robots"/>')==1,"indexing hold "+p)
            prefix=b"../" if p.startswith("roles/") else b"/" if p=="404.html" else b""
            require(actual.count(b'href="'+prefix+b'enterprise.html"')>=5,"missing native navigation "+p)
            if p in pages:require(actual.split(b"</head>",1)[0]==orig.split(b"</head>",1)[0],"original page metadata changed "+p)
        if p in deep or p=="enterprise.html":receipts.append({"path":p,"stage":digest(actual_stage),"candidate":digest(actual)})
    require(len([p for p in now if p.endswith(".html") and not p.startswith(".github/")])==99,"candidate population")
    require((ROOT/"styles.css").read_bytes()==read(BASE,"styles.css") and (ROOT/"founding-500.css").read_bytes()==read(BASE,"founding-500.css"),"CSS preservation")
    require((ROOT/"founding-registration.js").read_bytes()==read(BASE,"founding-registration.js"),"registration client preservation")
    require(b"Object.freeze({enabled:false,apiBase:'',privacyNoticeVersion:''})" in (ROOT/"founding-registration.js").read_bytes(),"registration hold")
    require(b"connectWithConsent(){return false;}" in (ROOT/"telemetry.js").read_bytes(),"analytics hold")
    require(re.findall(rb'data-price-amount="([0-9]+)"',(ROOT/"pricing.html").read_bytes())==[b"499",b"599",b"999",b"2499"],"standard prices")
    e=(ROOT/"enterprise.html").read_bytes()
    require(b'id="enterprise-discovery"' in e and b'href="#enterprise-discovery"' in e and b'trial.html?segment=startup' not in e,"enterprise journey")
    require(b'<form' not in e and b'data-price-amount=' not in e,"enterprise live form or invented list price")
    require(b'id="enterprise-plan"' in (ROOT/"pricing.html").read_bytes(),"enterprise price route")
    require(b'id="enterprise-adoption"' in (ROOT/"getting-started.html").read_bytes(),"enterprise adoption route")
    require(b'id="enterprise-enquiry"' in (ROOT/"contact.html").read_bytes(),"enterprise enquiry route")
    d=json.loads((ROOT/".github/r41/ACTIVATION_REGISTER.json").read_text())
    require(d["authority"]=={"production":"NOT_GRANTED","liveRegistration":"HOLD","email":"HOLD","crm":"HOLD","indexing":"HOLD","analytics":"HOLD","campaign":"HOLD","payments":"HOLD","tenantProvisioning":"HOLD","incrementalSpend":"NOT_AUTHORISED"},"activation authority changed")
    require(git("status","--porcelain")==b"","dirty source")
    report={"source":git("rev-parse","HEAD").decode().strip(),"livePredecessor":LIVE,"r41":BASE,"staging":STAGE,"existingPages":98,"newPages":1,"nativeEnterpriseNavigationPages":99,"contextualEditPaths":deep,"textAndMarkupEdits":len(edits),"cssChanges":0,"assetsChanged":0,"javascriptChanged":["business-journey.js","telemetry.js"],"publicSitemapsChanged":False,"noindexPages":99,"authority":d["authority"],"receipts":receipts}
    Path("/tmp/r46-source.json").write_text(json.dumps(report,indent=2)+"\n");print("R46_SOURCE_RESULT "+json.dumps(report),flush=True)
if __name__=="__main__":main()

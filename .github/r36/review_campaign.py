"""Offline campaign review: prove copy inventory, links, asset references and activation holds.
No publishing, network activity, messages, ads, credentials or customer records.
"""
import hashlib,json,subprocess
from pathlib import Path
from html.parser import HTMLParser
from urllib.parse import urlsplit
ROOT=Path(__file__).resolve().parents[2]
BASE="dde5ed022a01e4ab225f0224cabf0483bff784ba"
CHANNELS={"website","search-seo","google-ads","linkedin","facebook","instagram","whatsapp","email"}
PHASES={"PREVIEW","AFTER_AUTHORISED_OPEN"}
def git(*a):return subprocess.check_output(["git",*a],cwd=ROOT)
def require(ok,msg):
    if not ok:raise RuntimeError(msg)
class IDs(HTMLParser):
    def __init__(self,raw):
        super().__init__();self.ids=[];self.feed(raw.decode("utf-8"))
    def handle_starttag(self,t,attrs):
        a=dict(attrs)
        if "id" in a:self.ids.append(a["id"])
    handle_startendtag=handle_starttag
def main():
    source=git("rev-parse","HEAD").decode().strip()
    require(not [p for p in git("diff","--name-only",BASE,"HEAD").decode().splitlines() if not p.startswith(".github/")],"public source changed")
    p=ROOT/".github/r36/CAMPAIGN_DRAFT.json";raw=p.read_bytes();d=json.loads(raw)
    require(d["websiteBaseline"]==BASE and d["status"]=="REVIEW_ONLY_NO_PUBLICATION","authority")
    require(d["budget"]=={"currency":"ZAR","approvedCeiling":None,"approvedSpend":0,"paidCampaignEnabled":False},"unapproved budget")
    require(d["privacy"]=={"approvedMarketingList":False,"providerSelected":False,"analyticsEnabled":False},"privacy hold")
    rows=d["channels"];require(len(rows)==16 and len({r["id"] for r in rows})==16,"inventory")
    require({(r["channel"],r["phase"]) for r in rows}=={(c,p) for c in CHANNELS for p in PHASES},"channel/phase partition")
    require(all(not m["live"] for m in d["metrics"]),"live measurement enabled")
    receipts=[]
    for r in rows:
        require(r["status"]=="DRAFT_DO_NOT_PUBLISH" and r["publicationAuthorised"] is False and r["spendAuthorised"] is False,"publication gate "+r["id"])
        u=urlsplit(r["destination"]);require(u.scheme=="https" and u.netloc=="www.turbine-os.com" and not u.query,"destination not fixed canonical")
        path=u.path.lstrip("/") or "index.html";require(path=="founding-500.html","unexpected destination")
        ids=IDs(git("show",BASE+":"+path)).ids
        expected="f500-offer" if r["phase"]=="PREVIEW" else "f500-registration"
        require(u.fragment==expected and ids.count(expected)==1,"fragment mismatch "+r["id"])
        asset=r["asset"]
        if asset:
            require(asset.startswith("assets/") and ".." not in asset and (ROOT/asset).is_file(),"asset reference")
            require((ROOT/asset).read_bytes()==git("show",BASE+":"+asset),"approved asset changed")
        if r["channel"]=="google-ads":
            require(len(r["headlines"])==3 and len(r["descriptions"])==2,"draft ad inventory")
            require(all(0<len(h)<=30 for h in r["headlines"]) and all(0<len(t)<=90 for t in r["descriptions"]),"internal draft length ceiling")
        else:
            require(bool(r["headline"].strip()) and bool(r["body"].strip()),"missing draft copy")
        if r["channel"] in {"email","whatsapp"}:
            require("marketing opt-in" in r.get("recipientRule",""),"recipient permission")
        receipts.append({"id":r["id"],"channel":r["channel"],"phase":r["phase"],"destination":r["destination"],"asset":asset,"draft":True})
    # Preserve existing source holds rather than testing against a newly invented mock.
    require(b"enabled:false" in (ROOT/"founding-registration.js").read_bytes(),"registration hold")
    require(b"connectWithConsent(){return false;}" in (ROOT/"telemetry.js").read_bytes(),"telemetry hold")
    require(b'content="noindex, follow"' in (ROOT/"founding-500.html").read_bytes(),"Founding 500 indexing hold")
    require(git("status","--porcelain")==b"","source mutation")
    result={"source":source,"baseline":BASE,"draftSha256":hashlib.sha256(raw).hexdigest(),"channels":len(CHANNELS),"drafts":len(rows),"receipts":receipts,"publication":"HOLD","spendZAR":0,"scope":"Offline structure/link/asset/hold verification only. Copy, claims, recipient permission and final advertising acceptance require human review."}
    Path("/tmp/r36-campaign-review.json").write_text(json.dumps(result,indent=2)+"\n");print("R36_RESULT "+json.dumps({k:v for k,v in result.items() if k!="receipts"}),flush=True)
if __name__=="__main__":main()

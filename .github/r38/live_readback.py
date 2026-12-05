"""Verify all 148 served public files of the exact unchanged R37 tree.
Read-only GET, restricted redirects, no customer interactions.
"""
import json,subprocess,hashlib,importlib.util,time,socket
from pathlib import Path
from urllib.parse import quote
ROOT=Path(__file__).resolve().parents[2]
BASE="52f5d328ef89be1d263205b65781d2934c9e084a"
spec=importlib.util.spec_from_file_location("r23",ROOT/".github/r23/public_http_qualification.py")
r23=importlib.util.module_from_spec(spec);spec.loader.exec_module(r23)
def main():
    m=json.loads((ROOT/".github/r38/GOLD_BASELINE.json").read_text())
    rows=[];issues=[];redirects=[];dns={}
    for host in sorted(r23.HOSTS):
        try:dns[host]={"addressCount":len({x[4][0] for x in socket.getaddrinfo(host,443,type=socket.SOCK_STREAM)})}
        except Exception as e:issues.append([host,"DNS",str(e)])
    status,final,_,body=r23.request(r23.ORIGIN+"/")
    if status!=200 or final!=r23.ORIGIN+"/" or body!=(ROOT/"index.html").read_bytes():raise RuntimeError("live baseline homepage mismatch or unavailable")
    for f in m["publicFiles"]:
        if not f["served"]:continue
        p=f["path"];url=r23.ORIGIN+("/" if p=="index.html" else "/"+quote(p,safe="/"))
        try:
            code,end,headers,raw=r23.request(url)
            same=raw==(ROOT/p).read_bytes()
            row={"path":p,"http":code,"final":end,"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest(),"exact":same}
            if (code not in (200,404) if p=="404.html" else code!=200) or end!=url or not same:issues.append([p,"HTTP/identity",code,end,same])
            if p.endswith(".html"):
                h=r23.Head(raw);canonical=r23.ORIGIN+"/occupations.html" if p=="occupation.html" else url
                if h.robots!=["noindex, follow"] or h.canon!=[canonical]:issues.append([p,"metadata mismatch",h.robots,h.canon])
            rows.append(row)
        except Exception as e:issues.append([p,"read error",str(e)])
        time.sleep(.25)
    for url in ("http://turbine-os.com/","http://www.turbine-os.com/","https://turbine-os.com/"):
        try:
            code,end,_,_=r23.request(url);redirects.append({"from":url,"to":end,"status":code})
            if code!=200 or end!=r23.ORIGIN+"/":issues.append([url,"canonical redirect",code,end])
        except Exception as e:issues.append([url,"redirect error",str(e)])
    try:
        code,end,_,body=r23.request(r23.ORIGIN+"/r38-qualification-missing-6d50a3.html")
        if code!=404:issues.append(["missing path","expected 404",code])
    except Exception as e:issues.append(["missing path","request error",str(e)])
    result={"source":subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT,text=True).strip(),"deployedBaseline":BASE,"expected":148,"checked":len(rows),"matched":sum(r["exact"] for r in rows),"html":sum(r["path"].endswith(".html") for r in rows),"dns":dns,"redirects":redirects,"issues":issues,"rows":rows,"scope":"Read-only identity of all tracked served files, not live production service acceptance."}
    Path("/tmp/r38-live.json").write_text(json.dumps(result,indent=2)+"\n")
    print("R38_LIVE_RESULT "+json.dumps({k:v for k,v in result.items() if k!="rows"}),flush=True)
    if issues or result["matched"]!=148 or result["html"]!=98:raise SystemExit(1)
if __name__=="__main__":main()

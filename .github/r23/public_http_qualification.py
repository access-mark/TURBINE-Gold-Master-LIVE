"""Bounded public HTTP GET checks; no forms, credentials, or production mutations."""
from pathlib import Path
from hashlib import sha256
from urllib.parse import urlsplit, urljoin
from urllib.request import Request, build_opener, HTTPRedirectHandler
from urllib.error import HTTPError
from html.parser import HTMLParser
import json
import socket
import ssl
import subprocess
import time

ROOT=Path(__file__).resolve().parents[2]
HOSTS={"turbine-os.com","www.turbine-os.com"}
ORIGIN="https://www.turbine-os.com"
class RestrictedRedirect(HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        u=urlsplit(newurl)
        if u.scheme!="https" or u.hostname not in HOSTS or u.username or u.password or u.port not in (None,443):
            raise ValueError("redirect outside approved HTTPS origins")
        return super().redirect_request(req,fp,code,msg,headers,newurl)
class Head(HTMLParser):
    def __init__(self,b):
        super().__init__(convert_charrefs=True);self.robots=[];self.canon=[]
        self.feed(b.decode("utf-8",errors="strict"));self.close()
    def handle_starttag(self,t,attrs):
        a=dict(attrs)
        if t=="meta" and a.get("name","").lower()=="robots":self.robots.append(a.get("content",""))
        if t=="link" and a.get("rel")=="canonical":self.canon.append(a.get("href"))
    handle_startendtag=handle_starttag
def request(url):
    op=build_opener(RestrictedRedirect())
    req=Request(url,headers={"User-Agent":"TURBINE-Release-Qualification/1.0","Accept-Encoding":"identity","Cache-Control":"no-cache"},method="GET")
    try:r=op.open(req,timeout=15)
    except HTTPError as e:r=e
    with r:
        body=r.read(4*1024*1024+1)
        if len(body)>4*1024*1024:raise ValueError("response limit exceeded")
        return r.status,r.geturl(),dict(r.headers.items()),body
def main():
    pages=sorted(p.relative_to(ROOT).as_posix() for p in ROOT.rglob("*.html") if not any(x.startswith(".") for x in p.relative_to(ROOT).parts))
    if len(pages)!=98:raise ValueError("page count")
    rows=[];issues=[];dns={}
    for host in sorted(HOSTS):
        try:dns[host]={"addressCount":len({x[4][0] for x in socket.getaddrinfo(host,443,type=socket.SOCK_STREAM)})}
        except Exception as e:dns[host]={"error":str(e)};issues.append([host,"DNS",str(e)])
    # Abort early if primary domain is unreachable rather than repeat a network outage 98 times.
    try:
        status,final,headers,body=request(ORIGIN+"/")
        if status!=200:raise ValueError("homepage HTTP "+str(status))
    except Exception as e:
        print("R23_PUBLIC_RESULT "+json.dumps({"disposition":"BLOCKED","dns":dns,"homepageError":str(e),"pagesChecked":0}),flush=True)
        raise SystemExit(1)
    for p in pages+["styles.css","founding-500.css","founding-registration.js","robots.txt","sitemap.xml","sitemap-core.xml","sitemap-industries.xml","sitemap-occupations.xml"]:
        u=ORIGIN+("/" if p=="index.html" else "/"+p)
        try:
            status,final,headers,body=request(u)
            row={"path":p,"http":status,"final":final,"bodyMatchesCandidate":sha256(body).digest()==sha256((ROOT/p).read_bytes()).digest()}
            if (status not in (200,404) if p=="404.html" else status!=200) or final!=u:issues.append([p,"HTTP or redirect",status,final])
            if not row["bodyMatchesCandidate"]:issues.append([p,"body mismatch with checked-out source"])
            if p.endswith(".html"):
                h=Head(body);row.update({"robots":h.robots,"canonical":h.canon})
                if h.robots!=["noindex, follow"]:issues.append([p,"live noindex mismatch",h.robots])
                expected=ORIGIN+"/occupations.html" if p=="occupation.html" else u
                if h.canon!=[expected]:issues.append([p,"live canonical mismatch",h.canon])
            rows.append(row)
            print("R23_HTTP "+json.dumps(row),flush=True)
        except Exception as e:issues.append([p,"request error",str(e)])
        time.sleep(.35)
    redirects=[]
    for u in ("http://turbine-os.com/","http://www.turbine-os.com/","https://turbine-os.com/"):
        try:
            status,final,headers,body=request(u)
            redirects.append({"start":u,"status":status,"final":final})
            if status!=200 or final!=ORIGIN+"/":issues.append([u,"canonical redirect",status,final])
        except Exception as e:issues.append([u,"redirect error",str(e)])
    try:
        status,final,headers,body=request(ORIGIN+"/r23-qualification-missing-7ce391.html")
        if status!=404:issues.append(["missing path","expected HTTP 404",status])
    except Exception as e:issues.append(["missing path","request error",str(e)])
    report={"sourceCommit":subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT,text=True).strip(),"expectedPages":98,"pagesChecked":sum(x["path"].endswith(".html") for x in rows),"resourcesChecked":len(rows),"sourceMatches":sum(x["bodyMatchesCandidate"] for x in rows),"dns":dns,"redirects":redirects,"issues":issues,"scope":"Public HTTP and source identity only; no browser, Search Console ownership, or production authority"}
    print("R23_PUBLIC_RESULT "+json.dumps(report),flush=True)
    if issues:raise SystemExit(1)
if __name__=="__main__":main()

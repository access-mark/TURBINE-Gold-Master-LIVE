"""Independent public HTTPS parity against the currently merged R66-P2 tree.
Only GET public content; no credentials, no deploy, no mutations.
"""
import hashlib,json,subprocess,urllib.request,urllib.error
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
BASE="15e41c54e7421fecc74618da124355d722e60ed3"
URL="https://www.turbine-os.com/"
paths=("index.html","r66-film.css","r66-film.js","assets/turbine-film-poster-r66.webp","assets/turbine-film-r66.mp4")
rows=[]
for path in paths:
    expected=subprocess.check_output(["git","show",BASE+":"+path],cwd=ROOT)
    for variant in ("ordinary","fresh"):
        url=URL+("" if path=="index.html" else path)
        if variant=="fresh":url+="?r66-audit="+BASE[:12]
        req=urllib.request.Request(url,headers={"User-Agent":"TURBINE-R66-public-parity/1.0","Accept-Encoding":"identity",**({"Cache-Control":"no-cache"} if variant=="fresh" else {})})
        row={"path":path,"variant":variant,"expectedBytes":len(expected)}
        try:
            with urllib.request.urlopen(req,timeout=20) as r:
                actual=r.read(len(expected)+1024)
                row.update(status=r.status,url=r.geturl(),contentType=r.headers.get("Content-Type"),actualBytes=len(actual),sha256=hashlib.sha256(actual).hexdigest(),match=actual==expected)
        except Exception as e:row.update(error=str(e),match=False)
        rows.append(row)
        print("R66_PUBLIC_FILE "+json.dumps(row),flush=True)
# Fresh content must equal the released source. Ordinary cache mismatch is separately explicit.
fresh_ok=all(x["match"] for x in rows if x["variant"]=="fresh")
ordinary_ok=all(x["match"] for x in rows if x["variant"]=="ordinary")
print("R66_PUBLIC_PARITY "+json.dumps({"baseline":BASE,"freshMatch":fresh_ok,"ordinaryMatch":ordinary_ok,"rows":rows}),flush=True)
if not fresh_ok:raise SystemExit("Public release does not match R66-P2 or HTTPS fetch failed")

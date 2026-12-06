"""Read-only capture of the accepted public DM Sans stylesheet and served font bytes."""
import base64, functools, hashlib, http.server, importlib.util, json, re, threading
from pathlib import Path
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[2]
spec=importlib.util.spec_from_file_location("qa",ROOT/".github/r46/experience_qualification.py")
qa=importlib.util.module_from_spec(spec);spec.loader.exec_module(qa)
def require(ok,msg):
    if not ok:raise RuntimeError(msg)
def emit(name,body):
    require(len(body)<1500000,"unexpected public response size")
    encoded=base64.b64encode(body).decode("ascii")
    chunks=[encoded[i:i+3000] for i in range(0,len(encoded),3000)]
    print("R65D_REFERENCE_META "+json.dumps({"url":name,"sha256":hashlib.sha256(body).hexdigest(),"bytes":len(body),"chunks":len(chunks)}),flush=True)
    for i,chunk in enumerate(chunks):print("R65D_REFERENCE_CHUNK "+json.dumps({"url":name,"i":i,"data":chunk}),flush=True)
def main():
    with http.server.ThreadingHTTPServer(("127.0.0.1",0),functools.partial(qa.Handler,directory=str(ROOT))) as server:
        threading.Thread(target=server.serve_forever,daemon=True).start()
        origin="http://127.0.0.1:"+str(server.server_port)
        try:
            with sync_playwright() as pw:
                browser=pw.chromium.launch(headless=True)
                c,errors,blocked,bad,font=qa.make_context(browser,origin,390,844,"dark")
                p=c.new_page();responses={}
                def capture(response):
                    u=urlsplit(response.url)
                    if u.scheme=="https" and u.hostname in ("fonts.googleapis.com","fonts.gstatic.com") and u.port in (None,443) and not u.username and not u.password and response.status==200:
                        responses[response.url]=response
                p.on("response",capture)
                require(qa.ready(p,origin,"product-stack.html"),"accepted source did not settle")
                print("R65D_REFERENCE_FONT_STATE "+json.dumps(p.evaluate("""async()=>{
                  const sample='ABCDEFGHIJKLMNOPQRSTUVWXYZ abcdefghijklmnopqrstuvwxyz 0123456789 Ā ā Ă ă Ą ą Č č Ē ē Ń ń Ū ū';
                  await Promise.all([300,400,500,600].map(w=>document.fonts.load(w+' 17px "DM Sans"',sample)));
                  await document.fonts.ready;
                  return {ua:navigator.userAgent,faces:[...document.fonts].filter(f=>f.family.replace(/["']/g,'')==='DM Sans').map(f=>({weight:f.weight,status:f.status,unicodeRange:f.unicodeRange,display:f.display})),resources:performance.getEntriesByType('resource').filter(r=>r.name.includes('fonts.googleapis.com')||r.name.includes('fonts.gstatic.com')).map(r=>({name:r.name,bytes:r.encodedBodySize}))};
                }""")),flush=True)
                require(not(errors or blocked or bad or font),"accepted source browser errors")
                require(any(urlsplit(x).hostname=="fonts.googleapis.com" for x in responses),"missing Google stylesheet receipt")
                for name,response in responses.items():
                    body=response.body()
                    require(body,"empty public font response")
                    if urlsplit(name).hostname=="fonts.gstatic.com":require(body[:4] in (b"wOF2",b"wOFF",b"\x00\x01\x00\x00"),"unexpected font format")
                    emit(name,body)
                c.close();browser.close()
        finally:server.shutdown()
if __name__=="__main__":main()

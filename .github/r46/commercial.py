"""R33: fail-closed production client and isolated synthetic response-contract tests.
All browser requests are intercepted and fulfilled or aborted; no live service calls.
The enabled configuration exists only in an in-memory test fixture, never in source.
"""
import argparse,json,re,subprocess
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
ROOT=Path(__file__).resolve().parents[2]
BASE="cf6ce18dcd75da8473affcd289a69dc5c8d35222"
ORIGIN="https://www.turbine-os.com"
API="https://api.turbine-os.com/v1/founding-500"
CLOSED="Object.freeze({enabled:false,apiBase:'',privacyNoticeVersion:''})"
OPEN="Object.freeze({enabled:true,apiBase:'"+API+"',privacyNoticeVersion:'synthetic-r33-v1'})"
NOTICE="synthetic-r33-v1"
def require(ok,msg):
    if not ok:raise AssertionError(msg)
def git(*a):return subprocess.check_output(["git",*a],cwd=ROOT)
def fixture():
    # Preserve the original R33 client oracle. Permit exactly one new page
    # identity in the local-only telemetry allowlist, and nothing else.
    for name in ("founding-registration.js","telemetry.js"):
        expected=git("show",BASE+":"+name)
        if name=="telemetry.js":
            before=b'"documents-and-approvals.html","experience.html"'
            after=b'"documents-and-approvals.html","enterprise.html","experience.html"'
            require(expected.count(before)==1,"ambiguous telemetry allowlist delta")
            expected=expected.replace(before,after,1)
        require((ROOT/name).read_bytes()==expected,"protected client changed beyond exact R46 scope "+name)
    raw=(ROOT/"founding-500.html").read_text()
    start=raw.index('<section class="f500 f500-section f500-registration" id="f500-registration"')
    end=raw.index("</section>",start)+len("</section>")
    section=raw[start:end]
    require('id="f500-registration-fields" disabled' in section,"missing static hold")
    client=(ROOT/"founding-registration.js").read_text()
    require(client.count(CLOSED)==1,"live configuration changed")
    return section,client
def run_case(browser,section,client,name,enabled=False,status=None,reply=None,js=True,host=ORIGIN):
    ctx=browser.new_context(java_script_enabled=js,service_workers="block")
    requests=[];unexpected=[];errors=[]
    source=client.replace(CLOSED,OPEN,1) if enabled else client
    html='<!doctype html><html lang="en"><head><meta charset="utf-8"><link rel="icon" href="data:,"></head><body>'+section+'<script>'+source+'</script></body></html>'
    headers={"access-control-allow-origin":host,"access-control-allow-methods":"GET, POST, OPTIONS","access-control-allow-headers":"Content-Type, Accept","cache-control":"no-store"}
    def route(r):
        q=r.request
        if q.is_navigation_request() and q.url.startswith(host+"/founding-500.html"):
            r.fulfill(status=200,content_type="text/html",body=html);return
        if q.url in (API+"/status",API+"/registrations"):
            requests.append({"method":q.method,"path":q.url.removeprefix(API),"payload":q.post_data_json if q.method=="POST" else None})
            if q.method=="OPTIONS":r.fulfill(status=204,headers=headers);return
            if q.method=="GET" and q.url.endswith("/status") and status is not None:
                r.fulfill(status=200,headers=headers,content_type="application/json",body=json.dumps(status));return
            if q.method=="POST" and q.url.endswith("/registrations") and reply is not None:
                code,body=reply;r.fulfill(status=code,headers=headers,content_type="application/json",body=json.dumps(body));return
        unexpected.append({"url":q.url,"method":q.method});r.abort()
    ctx.route("**/*",route)
    p=ctx.new_page();p.on("pageerror",lambda e:errors.append(str(e)))
    def disabled():
        fields=p.locator("#f500-registration-fields")
        require(fields.evaluate("e=>e.disabled&&e.matches(':disabled')"),"fieldset open")
        ctrls=p.locator("#f500-registration-form input,#f500-registration-form select,#f500-registration-form button")
        expect(ctrls).to_have_count(6)
        for ctrl in ctrls.all():expect(ctrl).to_be_disabled()
        require(p.locator("#f500-registration-form").evaluate("e=>Array.from(new FormData(e)).length===0"),"disabled form serializes data")
    try:
        p.goto(host+"/founding-500.html?enabled=true&apiBase=https%3A%2F%2Fexample.invalid",wait_until="load")
        if name in ("closed","no-js","wrong-origin","privacy-mismatch","service-closed"):
            if name in ("privacy-mismatch","service-closed","wrong-origin"):
                expect(p.locator("#f500-registration-state")).to_have_text("Not open")
            disabled()
            if js:
                p.evaluate("""()=>{localStorage.setItem('enabled','true');localStorage.setItem('apiBase','https://example.invalid');document.getElementById('f500-registration-form').dispatchEvent(new Event('submit',{cancelable:true,bubbles:true}))}""")
                p.wait_for_timeout(150)
            methods=[r["method"] for r in requests if r["method"]!="OPTIONS"]
            require(methods==(["GET"] if name in ("privacy-mismatch","service-closed") else []),"unexpected service calls")
        else:
            expect(p.locator("#f500-registration-state")).to_have_text("Interest list open")
            p.locator("#f500-reg-name").fill(" Synthetic Example ")
            p.locator("#f500-reg-email").fill("sample@example.invalid")
            p.locator("#f500-reg-business").fill(" Synthetic Business ")
            p.locator("#f500-reg-stage").select_option("startup")
            # Consent is mandatory: native validation must prevent an initial send.
            p.locator("#f500-reg-submit").click()
            p.wait_for_timeout(100)
            require(not any(r["method"]=="POST" for r in requests),"submission without consent")
            p.locator("#f500-reg-consent").check()
            p.locator("#f500-reg-submit").click()
            status_text={"accepted":"verification","rate-limited":"Too many requests","validation":"Please check","conflict":"unavailable","invalid-receipt":"could not confirm"}[name]
            expect(p.locator("#f500-registration-status")).to_contain_text(status_text)
            posts=[r for r in requests if r["method"]=="POST"];require(len(posts)==1,"unexpected POST count")
            require(posts[0]["payload"]=={"name":"Synthetic Example","email":"sample@example.invalid","business":"Synthetic Business","capacity":"startup","consent":True,"privacy_notice_version":NOTICE,"consent_purpose":"founding500-interest","source":"website-founding500"},"payload contract mismatch")
            if name in ("accepted","conflict"):
                disabled()
                p.evaluate("()=>document.getElementById('f500-registration-form').dispatchEvent(new Event('submit',{cancelable:true,bubbles:true}))")
                p.wait_for_timeout(100);require(sum(r["method"]=="POST" for r in requests)==1,"closed receipt replay")
            else:expect(p.locator("#f500-reg-submit")).to_be_enabled()
        require(not errors and not unexpected,"unexpected browser errors/requests")
        return {"case":name,"pass":True,"requests":requests,"unexpected":unexpected,"errors":errors}
    except Exception as e:
        return {"case":name,"pass":False,"error":str(e),"requests":requests,"unexpected":unexpected,"errors":errors}
    finally:ctx.close()
def main():
    a=argparse.ArgumentParser();a.add_argument("--output",type=Path,required=True);args=a.parse_args();out=args.output.resolve();require(out!=ROOT and ROOT not in out.parents,"external evidence");out.mkdir(parents=True,exist_ok=True)
    section,client=fixture();open_state={"state":"open","privacy_notice_version":NOTICE}
    cases=[{"name":"closed"},{"name":"no-js","js":False},{"name":"wrong-origin","enabled":True,"host":"https://preview.example.invalid"},{"name":"privacy-mismatch","enabled":True,"status":{"state":"open","privacy_notice_version":"wrong"}},{"name":"service-closed","enabled":True,"status":{"state":"closed","privacy_notice_version":NOTICE}}]
    for name,reply in (("accepted",(202,{"status":"verification_pending"})),("rate-limited",(429,{})),("validation",(422,{})),("conflict",(409,{})),("invalid-receipt",(202,{"status":"unknown"}))):
        cases.append({"name":name,"enabled":True,"status":open_state,"reply":reply})
    with sync_playwright() as pw:
        browser=pw.chromium.launch();rows=[run_case(browser,section,client,**c) for c in cases];browser.close()
    result={"source":git("rev-parse","HEAD").decode().strip(),"expected":10,"passed":sum(x["pass"] for x in rows),"rows":rows,"liveNetwork":False,"liveActivation":False,"scope":"Synthetic client contract only; no service, CRM, identity, consent persistence or email delivery acceptance."}
    (out/"commercial.json").write_text(json.dumps(result,indent=2)+"\n");print("R46_SYNTHETIC_RESULT "+json.dumps(result),flush=True)
    if result["passed"]!=10:raise SystemExit(1)
if __name__=="__main__":main()

"""R38: all-page runtime destination/control inventory and closed-form hostile cases.
Local isolated server only, using the previously accepted R24 network guard.
External links are inventoried but never followed. No live forms or services.
"""
import argparse,functools,http.server,importlib.util,json,subprocess,threading
from pathlib import Path
from urllib.parse import urlsplit,urljoin,unquote
from html.parser import HTMLParser
from playwright.sync_api import sync_playwright,expect
ROOT=Path(__file__).resolve().parents[2]
spec=importlib.util.spec_from_file_location("qa",ROOT/".github/r46/experience_qualification.py")
qa=importlib.util.module_from_spec(spec);spec.loader.exec_module(qa)
PROFILES={"desktop":(1920,1080,"dark"),"mobile":(390,844,"light")}
SENTINEL="R38_SYNTHETIC_QUALIFICATION"
def require(v,m):
    if not v:raise AssertionError(m)
class IDs(HTMLParser):
    def __init__(self,raw):
        super().__init__(convert_charrefs=True);self.ids=set();self.feed(raw)
    def handle_starttag(self,t,attrs):
        d=dict(attrs)
        if d.get("id"):self.ids.add(d["id"])
    handle_startendtag=handle_starttag
def destination(origin,path,href,ids,public):
    u=urlsplit(urljoin(origin+"/"+path,href))
    if u.scheme in ("mailto","tel"):return "external",None
    if u.scheme not in ("http","https") or u.username or u.password:return "invalid",href
    if u.netloc not in (urlsplit(origin).netloc,"www.turbine-os.com","turbine-os.com"):
        return ("external",None) if u.scheme=="https" else ("invalid",href)
    p=unquote(u.path).lstrip("/") or "index.html"
    if p.endswith("/"):p+="index.html"
    if p not in public:return "missing",href
    if u.fragment and p in ids and unquote(u.fragment) not in ids[p]:return "missing-fragment",href
    return "local",None
def page_audit(browser,origin,path,w,h,theme,ids,public,out):
    c,errors,blocked,bad,font=qa.make_context(browser,origin,w,h,theme)
    p=c.new_page();issues=[];row={"page":path,"theme":theme}
    try:
        require(qa.ready(p,origin,path),"unstable render")
        data=p.evaluate("""()=>{const visible=e=>{const r=e.getBoundingClientRect(),s=getComputedStyle(e);return r.width>0&&r.height>0&&s.display!=='none'&&s.visibility!=='hidden'};return {links:[...document.querySelectorAll('a[href]')].map(a=>({href:a.getAttribute('href'),visible:visible(a)})),ids:[...document.querySelectorAll('[id]')].map(e=>e.id),controls:[...document.querySelectorAll('button,input,select,textarea,summary')].map(e=>({tag:e.tagName,id:e.id,type:e.type||null,visible:visible(e),disabled:e.matches(':disabled')})),forms:[...document.forms].map(e=>({id:e.id,method:e.method,action:e.getAttribute('action'),fieldsetDisabled:e.querySelector('fieldset')?.matches(':disabled')??null})),images:[...document.images].filter(visible).map(e=>({src:e.currentSrc,alt:e.hasAttribute('alt'),loaded:e.complete&&e.naturalWidth>0})),robots:document.querySelector('meta[name=robots]')?.content,overflow:document.documentElement.scrollWidth-innerWidth,theme:document.documentElement.dataset.theme||'dark'}}""")
        require(data["theme"]==theme,"theme mismatch")
        if data["robots"]!="noindex, follow":issues.append("indexing hold")
        if data["overflow"]>1:issues.append(["horizontal overflow",data["overflow"]])
        if len(data["ids"])!=len(set(data["ids"])):issues.append("duplicate runtime IDs")
        current={**ids,path:set(data["ids"])}
        local=external=0
        for a in data["links"]:
            kind,err=destination(origin,path,a["href"],current,public)
            if err is not None:issues.append([kind,err])
            if kind=="local":local+=1
            if kind=="external":external+=1
        for img in data["images"]:
            if not(img["loaded"] and img["alt"]):issues.append(["image load or alt",img])
            if img["src"]:
                kind,err=destination(origin,path,img["src"],current,public)
                if kind!="local":issues.append(["unexpected image origin or path",img["src"],err])
        for f in data["forms"]:
            if f["id"]=="enquiry" and path in ("trial.html","contact.html"):
                if f["method"]!="dialog" or f["action"] is not None:issues.append(["preview form authority",f])
            elif f["id"]=="f500-registration-form" and path=="founding-500.html":
                if f["method"]!="post" or f["action"] is not None or not f["fieldsetDisabled"]:issues.append(["registration authority",f])
            elif f["id"]=="role-search-form" and path=="occupations.html":
                if f["method"]!="get" or f["action"]!="occupations.html":issues.append(["directory search authority",f])
            else:issues.append(["unreviewed form",f])
        guide=p.locator("#website-guide-trigger")
        guide_checked=False
        if guide.count() and guide.is_visible():
            guide.click();expect(p.locator("#website-guide-panel")).to_be_visible()
            expect(p.locator("#website-guide-close")).to_be_focused()
            p.keyboard.press("Escape")
            expect(p.locator("#website-guide-panel")).to_be_hidden();expect(guide).to_be_focused()
            guide_checked=True
        nav=p.locator("[data-chapters]")
        chapter_count=0
        if nav.count():
            require(nav.count()==1,"chapter inventory")
            links=nav.locator(".chapter-links a[href^='#']")
            chapter_count=links.count()
            require(chapter_count>0,"empty chapter navigation")
            for a in links.all():
                target=unquote(a.get_attribute("href")[1:])
                if target not in current[path]:issues.append(["missing chapter destination",target])
        row.update({"localLinks":local,"externalLinks":external,"controls":len(data["controls"]),"visibleControls":sum(x["visible"] for x in data["controls"]),"forms":data["forms"],"visibleImages":len(data["images"]),"guideChecked":guide_checked,"chapterTargets":chapter_count})
    except Exception as e:issues.append(str(e))
    finally:
        issues+=errors+blocked+bad+font
        if issues:
            try:p.screenshot(path=str(out/(path.replace("/","-")+"-failure.png")),animations="disabled")
            except Exception:pass
        c.close()
    row.update({"issues":issues,"pass":not issues})
    return row
def hostile(browser,origin,path,w,h,theme,js):
    c,errors,blocked,bad,font=qa.make_context(browser,origin,w,h,theme,js=js)
    p=c.new_page();network=[];issues=[]
    p.on("request",lambda r:network.append({"url":r.url,"method":r.method,"body":r.post_data or ""}))
    try:
        url=origin+"/"+path+("?enabled=true&apiBase=https%3A%2F%2Fexample.invalid&tier=__proto__" if path=="founding-500.html" else "")
        p.goto(url,wait_until="load",timeout=30000);p.wait_for_timeout(300)
        before=p.url;network.clear()
        if path=="founding-500.html":
            fields=p.locator("#f500-registration-fields")
            require(fields.evaluate("e=>e.disabled&&e.matches(':disabled')"),"fieldset enabled")
            ctrls=p.locator("#f500-registration-form input,#f500-registration-form select,#f500-registration-form button")
            expect(ctrls).to_have_count(6)
            for node in ctrls.all():expect(node).to_be_disabled()
            require(fields.evaluate("e=>Array.from(new FormData(e.form)).length===0"),"form serializes data")
            if js:
                p.evaluate("""s=>{document.querySelector('#f500-reg-name').value=s;document.querySelector('#f500-reg-email').value=s+'@example.invalid';document.querySelector('#f500-reg-business').value=s;document.querySelector('#f500-reg-consent').checked=true;document.querySelector('#f500-registration-form').dispatchEvent(new Event('submit',{cancelable:true,bubbles:true}))}""",SENTINEL)
        else:
            expect(p.locator("#enquiry")).to_have_attribute("method","dialog")
            p.locator("#name").fill(SENTINEL);p.locator("#email").fill(SENTINEL+"@example.invalid");p.locator("#organisation").fill(SENTINEL)
            for node in p.locator("#enquiry textarea[required]").all():node.fill(SENTINEL+" synthetic enquiry test only")
            p.locator("#enquiry button[type=submit]").click()
            if js:expect(p.locator("#form-status")).to_contain_text("pass the local")
        p.wait_for_timeout(300)
        require(p.url==before,"unexpected navigation")
        if js:
            evidence=p.evaluate("""()=>({telemetry:TURBINE_Telemetry.inspect(),connected:TURBINE_Telemetry.connectWithConsent(),storage:{local:{...localStorage},session:{...sessionStorage}}})""")
            require(evidence["connected"] is False,"live telemetry connector")
            require(SENTINEL not in json.dumps(evidence),"synthetic fields persisted or leaked into telemetry")
        require(not any(r["method"] not in ("GET","HEAD") or SENTINEL in r["url"] or SENTINEL in r["body"] for r in network),"unexpected form transmission")
    except Exception as e:issues.append(str(e))
    finally:
        issues+=errors+blocked+bad+font
        c.close()
    return {"page":path,"javascript":js,"issues":issues,"requestsAfterLoad":len(network),"pass":not issues}
def main():
    a=argparse.ArgumentParser();a.add_argument("--profile",choices=PROFILES,required=True);a.add_argument("--output",type=Path,required=True);args=a.parse_args()
    out=args.output.resolve();require(ROOT!=out and ROOT not in out.parents,"external evidence");out.mkdir(parents=True,exist_ok=True)
    # Enumerate the exact current Git source; source proof independently enforces population and allowed deltas.
    public={p for p in subprocess.check_output(["git","ls-tree","-r","--name-only","HEAD"],cwd=ROOT,text=True).splitlines() if not p.startswith(".") and p not in ("CNAME",)}
    pages=sorted(x for x in public if x.endswith(".html"));require(len(pages)==100,"page count")
    ids={p:IDs((ROOT/p).read_text()).ids for p in pages};w,h,theme=PROFILES[args.profile];rows=[];hostile_rows=[]
    with http.server.ThreadingHTTPServer(("127.0.0.1",0),functools.partial(qa.Handler,directory=str(ROOT))) as server:
        threading.Thread(target=server.serve_forever,daemon=True).start();origin="http://127.0.0.1:"+str(server.server_port)
        try:
            with sync_playwright() as pw:
                browser=pw.chromium.launch(headless=True)
                for path in pages:
                    row=page_audit(browser,origin,path,w,h,theme,ids,public,out);rows.append(row)
                    print("R38_PAGE "+json.dumps(row),flush=True)
                for path in ("trial.html","contact.html","founding-500.html"):
                    for js in (True,False):
                        r=hostile(browser,origin,path,w,h,theme,js);hostile_rows.append(r);print("R38_HOSTILE "+json.dumps(r),flush=True)
                browser.close()
        finally:server.shutdown()
    result={"source":subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT,text=True).strip(),"profile":args.profile,"viewport":[w,h],"theme":theme,"expectedPages":100,"passedPages":sum(r["pass"] for r in rows),"localLinkOccurrences":sum(r.get("localLinks",0) for r in rows),"externalLinkOccurrencesInventoryOnly":sum(r.get("externalLinks",0) for r in rows),"controlOccurrencesInventoryOnly":sum(r.get("controls",0) for r in rows),"guideOpenCloseChecks":sum(r.get("guideChecked",False) for r in rows),"chapterTargets":sum(r.get("chapterTargets",0) for r in rows),"hostileExpected":6,"hostilePassed":sum(r["pass"] for r in hostile_rows),"scope":"All-page runtime destination/control inventory; Guide open/close on visible triggers; six synthetic closed-form tests per profile. Not individual activation of every control, external URL health, physical-device testing or penetration-test certification."}
    (out/"runtime.json").write_text(json.dumps({"summary":result,"pages":rows,"hostile":hostile_rows},indent=2)+"\n")
    print("R46_RUNTIME_RESULT "+json.dumps(result),flush=True)
    if result["passedPages"]!=100 or result["hostilePassed"]!=6:raise SystemExit(1)
if __name__=="__main__":main()

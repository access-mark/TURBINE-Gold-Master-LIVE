"""R65D P4 diagnostic only: compare bounded delivery strategies before admission."""
import argparse, importlib.util, json, re, shutil, statistics, subprocess, tarfile, tempfile
from contextlib import ExitStack
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[2]
BASE="aa9d80cfc81ac43725b7e3345b3e6365cfd3550c"
P1="8365b46ab1d39e4feea1edc25da15bb13f3c05d2"
P3="cb7eaaa43f1e0109e27cae0b2fdd3c4e2afb12ba"
spec=importlib.util.spec_from_file_location("lab",ROOT/".github/r26/performance_lab.py")
lab=importlib.util.module_from_spec(spec);spec.loader.exec_module(lab)
CASES={"mobile":[("index.html","light"),("enterprise.html","dark"),("product-stack.html","dark"),("product-stack.html","light")],
       "desktop":[("command.html","light"),("product-stack.html","dark")]}
VARIANTS={"baseline":(BASE,False,False),"remote-p1":(P1,False,False),"local-p3":(P3,False,False),
          "local-css-first":(P3,True,False),"local-lazy-logos":(P3,False,True),
          "local-combined":(P3,True,True),"remote-lazy-logos":(P1,False,True)}
# Append diagnostic observations only; retain accepted observer and validity logic.
anchor="return {lcpMs:"
assert lab.READ.count(anchor)==1
lab.READ=lab.READ.replace(anchor,"""return {brand:Array.from(document.querySelectorAll('.header .brand-mark img')).map(i=>({class:i.className,shown:!!i.getClientRects().length,complete:i.complete,naturalWidth:i.naturalWidth})),
  deliveryTimings:resources.filter(e=>/fonts\\.googleapis|fonts\\.gstatic|\\/assets\\/fonts\\/|logo-(dark|light)|\\/styles\\.css|\\/founding-500\\.css|turbine-r64-/.test(e.name)).map(e=>({url:e.name,initiator:e.initiatorType,start:Math.round(e.startTime),end:Math.round(e.responseEnd),bytes:e.encodedBodySize})),lcpMs:""")
def require(v,msg):
    if not v:raise RuntimeError(msg)
def extract(ref,dest,tmp):
    dest.mkdir()
    archive=tmp/(dest.name+".tar")
    with archive.open("wb") as f:subprocess.run(["git","archive",ref],cwd=ROOT,stdout=f,check=True)
    with tarfile.open(archive) as f:f.extractall(dest,filter="data")
    archive.unlink()
def patch(root,paths,css_first,lazy_logos):
    for path in paths:
        p=root/path;s=p.read_text(encoding="utf-8");original=s
        if css_first:
            font=r'(<link rel="preload" as="font" href="assets/fonts/dm-sans-v17-reference-latin\.woff2" type="font/woff2" crossorigin="anonymous"/>)'
            stylesheet=r'(<link href="styles\.css" rel="stylesheet"/>)'
            s,n=re.subn(font+stylesheet,r'\2\1',s)
            require(n==1,"font and stylesheet order "+path)
        if lazy_logos:
            # Keep both existing theme assets and all size/source/alt attributes.
            # Native lazy discovery means hidden brand images need not compete
            # with text on a cold load; no JS or new artwork required.
            s,n=re.subn(r'(<img\b[^>]*class="logo-(?:dark|light)"[^>]*)(/>)',lambda m:m[1]+' loading="lazy"'+m[2],s)
            require(n==4,"expected header/footer theme logo inventory "+path+" "+str(n))
        if css_first or lazy_logos:require(s!=original,"missing diagnostic edit "+path)
        p.write_text(s,encoding="utf-8")
def main():
    p=argparse.ArgumentParser();p.add_argument("--profile",choices=CASES,required=True);p.add_argument("--output",type=Path,required=True);args=p.parse_args()
    cases=CASES[args.profile];paths={x[0] for x in cases};out=args.output.resolve();out.mkdir(parents=True,exist_ok=True)
    require(out!=ROOT and ROOT not in out.parents,"external evidence required")
    rows=[]
    with tempfile.TemporaryDirectory(prefix="r65d-preflight-") as td,ExitStack() as stack:
        tmp=Path(td);sources={}
        for ref in (BASE,P1,P3):
            root=tmp/ref[:10];extract(ref,root,tmp);sources[ref]=root
        origins={}
        for name,(ref,order,logos) in VARIANTS.items():
            if order or logos:
                root=tmp/name;shutil.copytree(sources[ref],root);patch(root,paths,order,logos)
            else:root=sources[ref]
            origins[name]=lab.start_server(stack,root)
        with sync_playwright() as pw:
            browser=pw.chromium.launch(headless=True)
            for path,theme in cases:
                for repeat in range(3):
                    order=list(origins)
                    if repeat%2:order.reverse()
                    for name in order:
                        row={"profile":args.profile,"page":path,"theme":theme,"repeat":repeat+1,"variant":name}
                        try:
                            m=lab.one(browser,origins[name],path,lab.PROFILES[args.profile],theme)
                            shown=[x for x in m["brand"] if x["shown"]]
                            m["visibleBrandReady"]=len(shown)==1 and all(x["complete"] and x["naturalWidth"]>0 for x in shown)
                            row["metrics"]=m
                        except Exception as e:row["error"]=str(e)
                        rows.append(row)
                        print("R65D_PREFLIGHT_SAMPLE "+json.dumps(row),flush=True)
                        (out/"samples.json").write_text(json.dumps(rows,indent=2))
            browser.close()
    groups=[];eligible={name:True for name in VARIANTS if name!="baseline"}
    for path,theme in cases:
        summary={}
        for name in VARIANTS:
            samples=[r["metrics"] for r in rows if r["page"]==path and r["theme"]==theme and r["variant"]==name and r.get("metrics",{}).get("valid") and r["metrics"].get("visibleBrandReady")]
            summary[name]={"valid":len(samples),"median":{k:round(statistics.median(s[k] for s in samples),3) if samples else None for k in ("lcpMs","fcpMs","cls","encodedNetworkBytes")}}
        b=summary["baseline"];require(b["valid"]==3,"invalid original reference case")
        for name in eligible:
            c=summary[name];x=b["median"];y=c["median"]
            issues=[]
            if c["valid"]!=3:issues.append("invalid sample/visible brand")
            else:
                if y["lcpMs"]>x["lcpMs"]+max(100,.10*x["lcpMs"]):issues.append("LCP regression")
                if y["cls"]>.05 or y["cls"]>x["cls"]+.005:issues.append("CLS regression")
                if args.profile=="mobile" and path=="index.html" and y["lcpMs"]>=2000:issues.append("priority mobile LCP")
                if path in ("enterprise.html","product-stack.html","command.html") and (y["cls"]>.05 or y["lcpMs"]>=2500):issues.append("absolute cold-load budget")
            c["issues"]=issues;eligible[name]=eligible[name] and not issues
        groups.append({"page":path,"theme":theme,"variants":summary})
    result={"profile":args.profile,"expected":len(cases)*len(VARIANTS)*3,"observed":len(rows),"eligibleForFullRegression":eligible,"cases":groups,"scope":"Diagnostic only. Unchanged R64 performance thresholds and historical baseline; visible brand check added. Not full qualification or production authority."}
    (out/"summary.json").write_text(json.dumps(result,indent=2));print("R65D_PREFLIGHT_RESULT "+json.dumps(result),flush=True)
    require(len(rows)==result["expected"],"incomplete diagnostic")
if __name__=="__main__":main()

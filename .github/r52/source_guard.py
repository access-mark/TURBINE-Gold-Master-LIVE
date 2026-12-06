"""R52: exact source preservation. Allow only normal-flow responsive CTA and nonbreaking price-link spaces."""
from pathlib import Path
import subprocess, re, json

ROOT=Path(__file__).resolve().parents[2]
BASE="5485fa79cf93423d1d8ea7a7d7138d251d992d4c"
PATHS={"styles.css","founding-500.css","pricing.html","site.js",".github/r52/enterprise.py",".github/r52/cta_geometry.py",".github/r52/source_guard.py",".github/workflows/r52-final-regression.yml"}
def require(ok,msg):
    if not ok:raise AssertionError(msg)
def git(*args):
    return subprocess.check_output(["git",*args],cwd=ROOT)
def main():
    changed=set(git("diff","--name-only",BASE,"HEAD").decode().splitlines())
    require(changed==PATHS,"unexpected changed paths: "+str(sorted(changed^PATHS)))
    css=git("show",BASE+":styles.css").decode("utf-8")
    before="/* In a short viewport or with large text, never sacrifice the content viewport. */\n@media (max-height: 24em) {\n  .trial-launch {\n    position: relative;\n    inset: auto;\n    display: flex;\n    width: fit-content;\n    margin: 32px max(var(--page-gutter),var(--trial-edge)) 36px auto;\n  }\n  html.has-trial-launch {\n    scroll-padding-bottom: 0;\n  }\n  html.has-trial-launch .footer {\n    padding-block-end: 24px;\n  }\n  html:has(:is(input,select,textarea,[contenteditable=true]):focus) .trial-launch:not(:focus),.trial-launch[data-focus-overlap]:not(:focus) {\n    opacity: 1;\n    pointer-events: auto;\n  }\n}"
    after="/* On narrow or short viewports the gold entry point belongs in normal flow,\n   never on top of a customer action, text, calculator or form. */\n@media (max-width: 768px), (max-height: 24em) {\n  .trial-launch {\n    position: relative;\n    z-index: auto;\n    inset: auto;\n    display: flex;\n    width: fit-content;\n    margin: var(--grid-space) var(--page-gutter) var(--grid-space) auto;\n  }\n  html.has-trial-launch {\n    scroll-padding-bottom: 0;\n  }\n  html.has-trial-launch .footer {\n    padding-block-end: 24px;\n  }\n  html:has(:is(input,select,textarea,[contenteditable=true]):focus) .trial-launch:not(:focus),.trial-launch[data-focus-overlap]:not(:focus) {\n    opacity: 1;\n    pointer-events: auto;\n  }\n}"
    require(css.count(before)==1,"ambiguous original CTA block")
    require((ROOT/"styles.css").read_text(encoding="utf-8")==css.replace(before,after,1),"unexpected CSS delta")
    campaign_css=git("show",BASE+":founding-500.css").decode("utf-8")
    old_campaign_rule="html.f500-campaign-in-view .trial-launch:not(:focus) {\n  visibility: hidden;\n  pointer-events: none;\n}"
    new_campaign_rule="/* Suppress only the floating CTA while the campaign hero is visible.\n   The normal-flow narrow/short-screen CTA must remain available. */\n@media (width > 768px) and (height > 24em) {\n  html.f500-campaign-in-view .trial-launch:not(:focus) {\n    visibility: hidden;\n    pointer-events: none;\n  }\n}"
    require(campaign_css.count(old_campaign_rule)==1,"ambiguous campaign CTA rule")
    require((ROOT/"founding-500.css").read_text(encoding="utf-8")==campaign_css.replace(old_campaign_rule,new_campaign_rule,1),"unexpected campaign stylesheet delta")
    js=git("show",BASE+":site.js").decode("utf-8")
    for old,new in (("  if(headerRow&&typeof ResizeObserver==='function'){\n    const headerObserver=new ResizeObserver(()=>{\n      root.style.setProperty('--header-height',`${Math.ceil(headerRow.getBoundingClientRect().height+1)}px`);\n      syncHeaderMode();\n    });\n    headerObserver.observe(headerRow);\n    if(menu)headerObserver.observe(menu);\n  }","  if(headerRow&&typeof ResizeObserver==='function'){\n    let headerFrame=0;\n    function measureHeader(){\n      headerFrame=0;\n      const height=`${Math.ceil(headerRow.getBoundingClientRect().height+1)}px`;\n      if(root.style.getPropertyValue('--header-height')!==height){\n        root.style.setProperty('--header-height',height);\n      }\n      syncHeaderMode();\n    }\n    // Never mutate layout from within ResizeObserver delivery.\n    function scheduleHeader(){if(!headerFrame)headerFrame=requestAnimationFrame(measureHeader)}\n    const headerObserver=new ResizeObserver(scheduleHeader);\n    headerObserver.observe(headerRow);\n    if(menu)headerObserver.observe(menu);\n    scheduleHeader();\n  }"),("      root.style.setProperty('--trial-clearance',`${Math.ceil(rect.height+inset+22)}px`);","      const clearance=`${Math.ceil(rect.height+inset+22)}px`;\n      if(root.style.getPropertyValue('--trial-clearance')!==clearance){\n        root.style.setProperty('--trial-clearance',clearance);\n      }")):
        require(js.count(old)==1,"unexpected predecessor resize block")
        js=js.replace(old,new,1)
    require((ROOT/"site.js").read_text(encoding="utf-8")==js,"unexpected JavaScript delta")
    pricing=git("show",BASE+":pricing.html").decode("utf-8")
    replacements=[]
    def fix(m):
        s,n=re.subn(r' →</a>',"&nbsp;→</a>",m.group(0));replacements.append(n);return s
    expected=re.sub(r'<div class="price-plan-links">[\s\S]*?</div>',fix,pricing)
    require(len(replacements)==5 and sum(replacements)==6,"secondary link inventory")
    require((ROOT/"pricing.html").read_text(encoding="utf-8")==expected,"price, allowance, link or narrative changed")
    pages=[p for p in ROOT.rglob("*.html") if not any(x.startswith(".") for x in p.relative_to(ROOT).parts)]
    require(len(pages)==99,"public inventory")
    for p in pages:
        require('content="noindex, follow"' in p.read_text(encoding="utf-8"),"search hold changed: "+str(p))
    require(not (ROOT/"capacity-pricing.js").exists(),"removed configurator reintroduced")
    print("R52_SOURCE_RESULT "+json.dumps({"source":git("rev-parse","HEAD").decode().strip(),"baseline":BASE,"pages":len(pages),"changedPaths":sorted(changed),"publicChanges":["responsive CTA positioning","six nonbreaking link spaces","deferred header measurement and idempotent clearance updates","limit campaign suppression to fixed desktop CTA"],"commercialPreserved":True,"activationHoldsPreserved":True}),flush=True)
if __name__=="__main__":main()

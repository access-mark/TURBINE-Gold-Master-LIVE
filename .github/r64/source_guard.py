"""R64: exact seven-page hero integration, binary integrity and preservation."""
from pathlib import Path
import json, re, hashlib, subprocess
ROOT=Path(__file__).resolve().parents[2]
BASE="aa9d80cfc81ac43725b7e3345b3e6365cfd3550c"
def git(*args):return subprocess.check_output(["git",*args],cwd=ROOT)
def require(ok,msg):
    if not ok:raise AssertionError(msg)
def main():
    manifest=json.loads((ROOT/".github/r64/asset-manifest.json").read_text())
    require(manifest["baseline"]==BASE and len(manifest["pages"])==7,"manifest scope")
    target={x["page"]:x for x in manifest["pages"]}
    require(set(target)=={"platform.html","product-stack.html","enterprise.html","command.html","why-turbine.html","capabilities.html","about.html"},"page scope")
    assets=[a for x in target.values() for a in x["assets"]]
    require(len(assets)==15 and len({x["path"] for x in assets})==15,"asset inventory")
    allowed=set(target)|{x["path"] for x in assets}|{".github/r64/asset-manifest.json",".github/r64/source_guard.py",".github/r64/artwork.py",".github/r64/performance.py",".github/workflows/r64-enterprise-artwork.yml",".github/r63/page-visual-register.json",".github/r63/approved-artwork-manifest.json"}
    changed=set(git("diff","--name-only",BASE,"HEAD").decode().splitlines())
    require(changed==allowed,"unexpected or missing changed paths: "+str(sorted(changed^allowed)))
    pattern=re.compile(r'(<div class="page-hero"><div class="wrap"><div class="breadcrumb">[\s\S]*?</div>)([\s\S]*?)</div></div>(?=\s*(?:<div class="content">|<section\b))')
    pages=sorted(p for p in ROOT.rglob("*.html") if not any(x.startswith(".") for x in p.relative_to(ROOT).parts))
    require(len(pages)==100,"website inventory")
    for page in pages:
        name=page.relative_to(ROOT).as_posix()
        actual=page.read_text(encoding="utf-8")
        original=git("show",BASE+":"+name).decode("utf-8")
        require('content="noindex, follow"' in actual,"indexing hold "+name)
        if name not in target:
            require(actual==original,"unchanged public page modified: "+name)
            continue
        entry=target[name]
        matches=list(pattern.finditer(original))
        require(len(matches)==1 and "<h1" in matches[0].group(2),"original hero structure "+name)
        context_pages={"enterprise.html","platform.html","why-turbine.html","capabilities.html"}
        if name in context_pages:
            placement=entry.get("placement",{})
            require(placement.get("mode")=="context" and not entry.get("preload") and not entry.get("paragraphClassRemovals"),"context placement scope "+name)
            anchor=placement["anchor"]
            require(original.count(anchor)==1,"unique contextual anchor "+name)
            wrapper='<div class="enterprise-scope-followup" id="r64-architecture-visual">'+entry["figure"]+'</div>'
            if name=="capabilities.html":
                marker='<section class="r5-chapter" id="marketing-growth">'
                require(anchor.endswith(marker),"capability introduction boundary")
                insert=anchor.replace(marker,wrapper+marker,1)
            else:
                insert=anchor+wrapper
            require(insert==placement["insert"],"exact contextual artwork insertion "+name)
            require('loading="lazy" fetchpriority="low"' in entry["figure"],"deferred artwork discovery "+name)
            expected=original.replace(anchor,insert,1)
            require(matches[0].group(0) in actual,"original hero altered "+name)
        else:
            require(not entry.get("placement"),"unexpected contextual placement "+name)
            expected=pattern.sub(lambda m:m.group(1)+'<div class="split" id="r64-architecture-hero"><div>'+m.group(2)+'</div>'+entry["figure"]+'</div></div></div>',original,count=1)
        if entry.get("preload"):
            require(name=="product-stack.html" and expected.count("</head>")==1,"preload scope "+name)
            expected=expected.replace("</head>",entry["preload"]+"</head>")
        require(not entry.get("paragraphClassRemovals"),"original paragraph typography must remain intact")
        if name=="enterprise.html":
            section_pattern=r'<section class="section alt" aria-labelledby="enterprise-model-heading">[\s\S]*?</section>'
            sections=re.findall(section_pattern,expected)
            require(len(sections)==1,"enterprise model section inventory")
            model=sections[0]
            new_model=model
            for href,label in (("sales-and-crm.html","Explore CRM &amp; sales ↗"),("product-stack.html#run","Explore operations ↗"),("business-intelligence.html","Explore business intelligence ↗")):
                old_link='<a href="'+href+'">'+label+'</a>'
                new_link='<a class="btn ghost" href="'+href+'">'+label+'</a>'
                require(new_model.count(old_link)==1,"original enterprise model link "+href)
                new_model=new_model.replace(old_link,new_link,1)
            expected=expected.replace(model,new_model,1)
        require(actual==expected and actual.count(entry["figure"])==1,"change outside approved artwork and bounded accessibility/performance correction "+name)
        for tag in ("form","select","h1"):
            pat=rf'<{tag}\b[^>]*>[\s\S]*?</{tag}>'
            require(re.findall(pat,actual)==re.findall(pat,original),"original control or heading changed: "+name)
    for a in assets:
        f=ROOT/a["path"]
        require(f.is_file(),"missing artwork "+a["path"])
        raw=f.read_bytes()
        require(len(raw)==a["bytes"] and hashlib.sha256(raw).hexdigest()==a["sha256"],"binary changed "+a["path"])
        require(hashlib.sha1(("blob "+str(len(raw))+"\0").encode()+raw).hexdigest()==a["git"],"Git blob changed "+a["path"])
        require(raw[:4]==b"RIFF" and raw[8:12]==b"WEBP","invalid WebP "+a["path"])
    require(sum(a["bytes"] for a in assets)==manifest["totalAssetBytes"]<=850000,"asset family budget")
    original=(ROOT/"assets/turbine-r63-partner-1672.webp").read_bytes()
    require(len(original)==91648 and hashlib.sha256(original).hexdigest()=="cce8b18509c994031de3ae74574d791edba56110aa22e06c3006f72e4e477c25","accepted partnership image changed")
    print("R64P4_SOURCE_RESULT PASS: three hero and four contextual integrations; three native Enterprise model CTA hit areas, 15 verified WebPs, 93 other pages and all original content/control files preserved")
if __name__=="__main__":main()

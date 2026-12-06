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
        expected=pattern.sub(lambda m:m.group(1)+'<div class="split" id="r64-architecture-hero"><div>'+m.group(2)+'</div>'+entry["figure"]+'</div></div></div>',original,count=1)
        if entry.get("preload"):
            require(name in {"platform.html","capabilities.html","product-stack.html"} and expected.count("</head>")==1,"preload scope "+name)
            expected=expected.replace("</head>",entry["preload"]+"</head>")
        if entry.get("paragraphClassRemovals"):
            require(name=="enterprise.html" and len(entry["paragraphClassRemovals"])==2,"paragraph typography scope")
            for original_paragraph in entry["paragraphClassRemovals"]:
                require(expected.count(original_paragraph)==1 and original_paragraph.startswith('<p class="lead">'),"original enterprise paragraph")
                expected=expected.replace(original_paragraph,original_paragraph.replace(' class="lead"',"",1),1)
        require(actual==expected and actual.count(entry["figure"])==1,"change outside approved hero artwork and bounded performance correction "+name)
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
    print("R64P1_SOURCE_RESULT PASS: seven exact hero integrations, 15 verified WebPs, 93 other pages and all original content/control files preserved")
if __name__=="__main__":main()

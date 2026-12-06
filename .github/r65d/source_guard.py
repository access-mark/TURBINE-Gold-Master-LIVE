"""R65D-P3 exact paint and reference-font delivery source guard."""
from pathlib import Path
import json, subprocess, re, hashlib
ROOT=Path(__file__).resolve().parents[2]
BASE="2ea09a328654e715d85f06b5b63a294a0f558378"
def git(*a):return subprocess.check_output(["git",*a],cwd=ROOT).decode("utf-8")
def require(ok,msg):
    if not ok:raise AssertionError(msg)
def main():
    expected={"styles.css","founding-500.css",".github/r65d/FINISH_EDITS.json",".github/r65d/source_guard.py",".github/r65d/visual_compare.py",".github/workflows/r65d-blue-steel-depth.yml",".github/r65d/FONT_DELIVERY.json"}
    font=json.loads((ROOT/".github/r65d/FONT_DELIVERY.json").read_text(encoding="utf-8"))
    require(font["baseline"]==BASE and font["status"]=="CANDIDATE_NOT_QUALIFIED","font authority")
    require(font["referenceRun"]==47694522328 and font["referenceJob"]==146224354975,"reference provenance")
    pages=set(font["pages"])
    public_pages={p.relative_to(ROOT).as_posix() for p in ROOT.rglob("*.html") if not any(x.startswith(".") for x in p.relative_to(ROOT).parts)}
    require(len(pages)==len(font["pages"])==100 and pages==public_pages,"page inventory")
    require(len(font["assets"])==2 and {x["subset"] for x in font["assets"]}=={"latin","latin-ext"},"reference subset inventory")
    require(font["weights"]==[300,400,500,600],"reference weight inventory")
    resources=font["assets"]+[font["license"],font["reference"]]
    expected|=pages|{x["path"] for x in resources}
    require(set(git("diff","--name-only",BASE,"HEAD").splitlines())==expected,"unexpected change paths")
    for a in resources:
        data=(ROOT/a["path"]).read_bytes()
        require(git("hash-object",a["path"]).strip()==a["sha"],"blob mismatch "+a["path"])
        if "sha256" in a:require(hashlib.sha256(data).hexdigest()==a["sha256"] and len(data)==a["bytes"],"reference receipt mismatch "+a["path"])
        if a["path"].endswith(".woff2"):require(data[:4]==b"wOF2","WOFF2 signature "+a["path"])
    reference=(ROOT/font["reference"]["path"]).read_bytes().decode("ascii")
    for a in font["assets"]:
        require(reference.count(a["url"])==4,"original face reference inventory")
        reference=reference.replace(a["url"],a["path"])
    require(reference==font["newFaces"] and reference.count("@font-face")==8 and "https://" not in reference,"reference face descriptors changed")
    require(font["preloadAsset"]==next(x["path"] for x in font["assets"] if x["subset"]=="latin"),"critical preload subset")
    for path in sorted(pages):
        old=git("show",BASE+":"+path)
        head,sep,body=old.partition("</head>")
        require(sep=="</head>","missing head "+path)
        matches=re.findall(r'<link href="((?:\.\./|/)?)styles\.css" rel="stylesheet"/>',head)
        require(len(matches)==1,"stylesheet inventory "+path)
        prefix=matches[0]
        preload=f'<link rel="preload" as="font" href="{prefix}{font["preloadAsset"]}" type="font/woff2" crossorigin="anonymous"/>'
        for anchor in font["preconnects"]:
            require(head.count(anchor)==1,"preconnect inventory "+path)
            head=head.replace(anchor,"",1)
        require(head.count(font["oldPre"])==1,"font preload inventory "+path)
        head=head.replace(font["oldPre"],preload,1)
        require(head.count('as="font"')==1 and "fonts.googleapis.com" not in head and "fonts.gstatic.com" not in head,"local font policy "+path)
        require((ROOT/path).read_text(encoding="utf-8")==head+sep+body,"unexpected HTML changes "+path)
    paint=json.loads((ROOT/".github/r65d/FINISH_EDITS.json").read_text(encoding="utf-8"))
    require(paint["baseline"]==BASE and paint["status"]=="CANDIDATE_NOT_QUALIFIED" and len(paint["edits"])==10,"paint scope")
    for path in ("styles.css","founding-500.css"):
        candidate=git("show",BASE+":"+path)
        for e in paint["edits"]:
            if e["path"]!=path:continue
            require(candidate.count(e["before"])==1,"non-unique canonical edit")
            candidate=candidate.replace(e["before"],e["after"],1)
        if path=="styles.css":
            require(candidate.count(font["oldImport"])==1,"font import inventory")
            candidate=candidate.replace(font["oldImport"],font["newFaces"],1)
        require((ROOT/path).read_text(encoding="utf-8")==candidate,"unexpected CSS changes "+path)
    print("R65D P3 PASS: ten paint edits, 100 exact font-head changes, two original WOFF2 reference assets and OFL license, all page bodies and original assets preserved")
if __name__=="__main__":main()

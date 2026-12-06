"""R65D exact visual-only source guard."""
from pathlib import Path
import json, subprocess, re
ROOT=Path(__file__).resolve().parents[2]
BASE="2ea09a328654e715d85f06b5b63a294a0f558378"
def git(*a):return subprocess.check_output(["git",*a],cwd=ROOT).decode("utf-8")
def require(ok,msg):
    if not ok:raise AssertionError(msg)
def main():
    expected={"styles.css","founding-500.css",".github/r65d/FINISH_EDITS.json",".github/r65d/source_guard.py",".github/r65d/visual_compare.py",".github/workflows/r65d-blue-steel-depth.yml"}
    font=json.loads((ROOT/".github/r65d/FONT_DELIVERY.json").read_text(encoding="utf-8"))
    require(font["baseline"]==BASE and font["status"]=="CANDIDATE_NOT_QUALIFIED","font authority")
    pages=set(font["pages"])
    public_pages={p.relative_to(ROOT).as_posix() for p in ROOT.rglob("*.html") if not any(x.startswith(".") for x in p.relative_to(ROOT).parts)}
    require(len(pages)==len(font["pages"])==100 and pages==public_pages,"font page inventory")
    require(len(font["assets"])==8 and {(x["weight"],x["subset"]) for x in font["assets"]}=={(w,s) for w in (300,400,500,600) for s in ("latin","latin-ext")},"font inventory")
    require(font["weights"]==[400,500,600],"critical preload weights")
    assets=font["assets"]+[font["license"]]
    expected|=pages|{x["path"] for x in assets}|{".github/r65d/FONT_DELIVERY.json"}
    require(set(git("diff","--name-only",BASE,"HEAD").splitlines())==expected,"unexpected change paths")
    for a in assets:
        require(git("hash-object",a["path"]).strip()==a["sha"],"upstream font/license blob mismatch "+a["path"])
        if "bytes" in a:require((ROOT/a["path"]).stat().st_size==a["bytes"],"font length mismatch "+a["path"])
    for path in sorted(pages):
        old=git("show",BASE+":"+path)
        head,sep,body=old.partition("</head>")
        require(sep=="</head>","missing head "+path)
        matches=re.findall(r'<link href="((?:\.\./|/)?)styles\.css" rel="stylesheet"/>',head)
        require(len(matches)==1,"stylesheet inventory "+path)
        prefix=matches[0]
        preload="".join(f'<link rel="preload" as="font" href="{prefix}assets/fonts/dm-sans-v17-latin-{w}.woff2" type="font/woff2" crossorigin="anonymous"/>' for w in font["weights"])
        for anchor in font["preconnects"]:
            require(head.count(anchor)==1,"preconnect inventory "+path)
            head=head.replace(anchor,"",1)
        require(head.count(font["oldPre"])==1,"font preload inventory "+path)
        head=head.replace(font["oldPre"],preload,1)
        require(head.count('as="font"')==3 and "fonts.googleapis.com" not in head and "fonts.gstatic.com" not in head,"local font policy "+path)
        require((ROOT/path).read_text(encoding="utf-8")==head+sep+body,"unexpected HTML changes "+path)
    manifest=json.loads((ROOT/".github/r65d/FINISH_EDITS.json").read_text(encoding="utf-8"))
    require(manifest["baseline"]==BASE and manifest["status"]=="CANDIDATE_NOT_QUALIFIED" and len(manifest["edits"])==10,"manifest scope")
    for path in ("styles.css","founding-500.css"):
        candidate=git("show",BASE+":"+path)
        for e in manifest["edits"]:
            if e["path"]!=path:continue
            require(candidate.count(e["before"])==1,"non-unique canonical edit")
            candidate=candidate.replace(e["before"],e["after"],1)
        if path=="styles.css":
            require(candidate.count(font["oldImport"])==1,"font import inventory")
            candidate=candidate.replace(font["oldImport"],font["newFaces"],1)
        require((ROOT/path).read_text(encoding="utf-8")==candidate,"unexpected CSS changes "+path)
    print("R65D PASS: exact 10 paint edits; 100 exact font-only head changes, pinned local DM Sans and license; all HTML bodies, responsive artwork delivery, content, JS, original assets and activation controls unchanged")
if __name__=="__main__":main()

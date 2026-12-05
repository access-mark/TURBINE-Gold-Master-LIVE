"""R29 deterministic responsive assets and exact source proof."""
import argparse,io,json,re,subprocess
from hashlib import sha256
from pathlib import Path
from PIL import Image
ROOT=Path(__file__).resolve().parents[2]
BASE="954fe59f25773aefd4ed79d2645695a0f1fb97bf"
ASSETS={
"logo-dark-transparent.webp":(360,"logo-dark-transparent-r29-360.webp","ca4bc60069a2067d6f992503a2548e1c002daa6832ec77aa2978c99a3c275ff0",716),
"logo-light-transparent.webp":(360,"logo-light-transparent-r29-360.webp","374a41aca36f98c268543951323da00a269b7cc7b9daa85ca199192563d0e2a6",1382),
"today-dark.webp":(720,"today-dark-r29-720.webp","7687430c298cb8d972aa530bbb51b8bf250f8086f12cb0ec190d45dc0306da19",1440)}
def require(v,m):
    if not v:raise RuntimeError(m)
def git(*args):return subprocess.check_output(["git",*args],cwd=ROOT)
def old(path):return git("show",BASE+":"+path)
def digest(b):return sha256(b).hexdigest()
def pages():
    p=sorted(x for x in git("ls-tree","-r","--name-only",BASE).decode().splitlines() if x.endswith(".html") and not any(s.startswith(".") for s in x.split("/")))
    require(len(p)==98,"inventory")
    require(set(p)=={x.relative_to(ROOT).as_posix() for x in ROOT.rglob("*.html") if not any(s.startswith(".") for s in x.relative_to(ROOT).parts)},"page inventory differs")
    return p
def transform(path,raw):
    count={"logo":0,"today":0}
    def patch(m):
        tag=m.group(0)
        hit=re.search(rb'src="([^"]*/)?(logo-(?:dark|light)-transparent\.webp|today-dark\.webp)"',tag)
        if not hit:return tag
        name=hit.group(2).decode()
        if name=="today-dark.webp" and path not in ("index.html","founding-500.html"):return tag
        require(b"srcset=" not in tag and b"sizes=" not in tag and b"width=" in tag and b"height=" in tag,"unexpected image attributes "+path)
        prefix=hit.group(1) or b""
        w,new,_,original=ASSETS[name]
        srcset=prefix+new.encode()+b" "+str(w).encode()+b"w, "+prefix+name.encode()+b" "+str(original).encode()+b"w"
        sizes=b"178px" if name.startswith("logo-") else b"(max-width: 760px) calc(100vw - 36px), 1440px"
        count["logo" if name.startswith("logo-") else "today"]+=1
        tail=b"/>" if tag.endswith(b"/>") else b">"
        return tag[:-len(tail)].rstrip()+b' srcset="'+srcset+b'" sizes="'+sizes+b'"'+tail
    result=re.sub(rb'<img\b[^>]*>',patch,raw,flags=re.I)
    require(count["logo"]==4 and count["today"]=={"index.html":3,"founding-500.html":1}.get(path,0),"image occurrence mismatch "+path)
    require(result.count(b'content="noindex, follow" name="robots"')==1,"index hold changed "+path)
    return result,count
def main():
    a=argparse.ArgumentParser();a.add_argument("--apply",action="store_true");a.add_argument("--output",type=Path,required=True);args=a.parse_args()
    out=args.output.resolve();require(out!=ROOT and ROOT not in out.parents,"evidence outside source");out.mkdir(parents=True,exist_ok=True)
    records=[]
    for name,(w,new,expected,original_w) in ASSETS.items():
        path="assets/"+name;src=old(path)
        require((ROOT/path).read_bytes()==src,"original asset changed "+path)
        with Image.open(io.BytesIO(src)) as im:
            im.load();require(im.width==original_w,"original width mismatch")
            rgba=im.convert("RGBA").resize((w,round(im.height*w/im.width)),Image.Resampling.LANCZOS)
            metadata={k:im.info[k] for k in ("icc_profile","exif","xmp") if k in im.info};target=ROOT/"assets"/new
            if args.apply:
                require(not target.exists(),"candidate already exists")
                rgba.save(target,format="WEBP",lossless=True,method=6,exact=True,**metadata)
            data=target.read_bytes()
            require(digest(data)==expected,"not exact measured R27 derivative "+new)
            require(len(data)<len(src),"candidate not smaller")
            with Image.open(io.BytesIO(data)) as dec:
                require(dec.size==rgba.size and dec.convert("RGBA").tobytes()==rgba.tobytes(),"resampled fidelity "+new)
                require(all(dec.info.get(k)==v for k,v in metadata.items()),"metadata mismatch")
            records.append({"original":path,"candidate":"assets/"+new,"originalSha256":digest(src),"sha256":digest(data),"originalBytes":len(src),"candidateBytes":len(data),"dimensions":list(rgba.size),"exactResampledRGBA":True})
    receipts=[];counts={"logo":0,"today":0}
    for path in pages():
        original=old(path);expected,count=transform(path,original);p=ROOT/path
        if args.apply:
            require(p.read_bytes()==original,"unexpected predecessor "+path);p.write_bytes(expected)
        require(p.read_bytes()==expected,"unexpected HTML change "+path)
        for k in counts:counts[k]+=count[k]
        receipts.append({"page":path,"before":digest(original),"after":digest(expected),**count})
    require(counts=={"logo":392,"today":4},"image occurrence mismatch")
    for path in ("styles.css","site.js","founding-registration.js","CNAME","robots.txt"):
        require((ROOT/path).read_bytes()==old(path),"protected file changed "+path)
    require(b"enabled:false" in (ROOT/"founding-registration.js").read_bytes(),"registration hold")
    if not args.apply:
        public={p for p in git("diff","--name-only",BASE).decode().splitlines() if not p.startswith(".github/")}
        require(public==set(pages())|{"assets/"+v[1] for v in ASSETS.values()},"unexpected public delta")
    result={"baseline":BASE,"source":git("rev-parse","HEAD").decode().strip(),"pages":98,"modifiedImageTags":sum(counts.values()),"counts":counts,"assets":records,"receipts":receipts}
    (out/"source-proof.json").write_text(json.dumps(result,indent=2)+"\n")
    print("R29_SOURCE_RESULT "+json.dumps({k:v for k,v in result.items() if k!="receipts"}),flush=True)
if __name__=="__main__":main()

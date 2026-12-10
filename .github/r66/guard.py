"""R66 fail-closed source and media gate; never deploys."""
import hashlib,re,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
BASE="96c60b9e98a4630b9c03cc76ef0ae25f47101a4f"
assets={
"assets/turbine-film-r66.mp4":(2634850,"cda40af16026de08cfeb71e48cac886c239636e1c36f199481a0f559419c2c76"),
"assets/turbine-film-poster-r66.webp":(33762,"36da460b5117e10beb407f158909e286ed86cb9168be6df1045a4980688d9166")}
allowed={"index.html","r66-film.css","r66-film.js",".github/workflows/r66-cinematic-welcome.yml",".github/r66/guard.py",".github/r66/browser.py",".github/r66/public_parity.py",*assets}
changed=set(subprocess.check_output(["git","diff","--name-only",BASE,"HEAD"],cwd=ROOT,text=True).splitlines())
assert changed<=allowed, f"Unrelated paths: {changed-allowed}"
for name,(size,digest) in assets.items():
    p=ROOT/name
    assert p.is_file(),f"MEDIA NOT ADMITTED: missing {name}; do not merge"
    b=p.read_bytes()
    assert len(b)==size and hashlib.sha256(b).hexdigest()==digest,f"MEDIA NOT ADMITTED: wrong bytes for {name}"
old=subprocess.check_output(["git","show",BASE+":index.html"],cwd=ROOT)
assert hashlib.sha256(old).hexdigest()=="29f98a7d03857a7a7f8c2e80b9b649bb2be710d39be99d90c69a8e3071b0c6fa"
new=(ROOT/"index.html").read_bytes()
for pattern in [rb'<link href="r66-film.css\?v=66p3" rel="stylesheet"/>',rb'<a class="r66-film-launch".*?</a>',rb'<section class="r66-film".*?</section>',rb'<script src="r66-film.js\?v=66p3" defer></script>']:
    new,count=re.subn(pattern,b"",new,flags=re.S)
    assert count==1,(pattern,count)
assert new==old,"Protected homepage changed outside R66 insertion anchors"
assert (ROOT/"CNAME").read_text().strip()=="www.turbine-os.com"
print("R66 media and protected source integrity PASS")

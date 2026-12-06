"""R65B: prove the exact canonical button correction; all other public files unchanged."""
from pathlib import Path
import subprocess
ROOT=Path(__file__).resolve().parents[2]
BASE="1ee4280290764d80d03d728193b8ebd17eaefe2f"
def git(*a):return subprocess.check_output(["git",*a],cwd=ROOT).decode("utf-8")
def require(ok,msg):
    if not ok:raise AssertionError(msg)
def main():
    expected={"styles.css",".github/r65b/source_guard.py",".github/r65b/alignment.py",".github/workflows/r65b-button-alignment.yml"}
    require(set(git("diff","--name-only",BASE,"HEAD").splitlines())==expected,"unexpected path changes")
    old=git("show",BASE+":styles.css")
    anchor=".btn {\n  display: inline-flex;\n  align-items: center;\n  justify-content: center;\n  gap: 12px;\n  padding: 13px 17px 9px;"
    require(old.count(anchor)==1,"canonical rule inventory")
    require((ROOT/"styles.css").read_text(encoding="utf-8")==old.replace(anchor,anchor.replace("13px 17px 9px","11px 17px"),1),"unexpected CSS changes")
    print("R65B source PASS: symmetric canonical button padding; unchanged total padding and all other public files")
if __name__=="__main__":main()

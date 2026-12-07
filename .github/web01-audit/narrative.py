"""Read-only inventory and editorial audit. Flags are review observations, not semantic verdicts."""
import collections,html,json,re,subprocess,argparse
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
M=json.loads((ROOT/".github/web01-audit/BASELINE.json").read_text())
def git(*a):return subprocess.check_output(["git",*a],cwd=ROOT,text=True).strip()
def clean(s):return re.sub(r"\s+"," ",html.unescape(re.sub(r"<[^>]+>"," ",s))).strip()
def main():
    a=argparse.ArgumentParser();a.add_argument("--output",type=Path,required=True);args=a.parse_args()
    out=args.output.resolve();out.mkdir(parents=True,exist_ok=True)
    assert git("rev-parse",M["baseline"]+"^{tree}")==M["tree"]
    changes=git("diff","--name-only",M["baseline"],"HEAD").splitlines()
    assert all(p.startswith(".github/web01-audit/") or p==".github/workflows/web01-r65k-full-release-audit.yml" for p in changes),"public source changed"
    paths=sorted(p.relative_to(ROOT).as_posix() for p in ROOT.rglob("*.html") if not any(x.startswith(".") for x in p.relative_to(ROOT).parts))
    assert len(paths)==100
    rows=[];cross=collections.defaultdict(list)
    patterns={
      "live_claim_review":r"\b(?:fully live|now (?:live|available|open)|available today|start your trial today|instant activation|guaranteed (?:savings|admission|results)|automatically (?:charged|billed|upgraded)|unlimited)\b",
      "route_or_plan_review":r"\b(?:two|2)\s+(?:(?:permanent|enduring|commercial|acquisition|adoption)\s+)?routes\b|\b(?:four|4)\s+(?:subscription|pricing)\s+(?:plans|profiles|bands|tiers)\b",
      "time_or_offer_review":r"\b(?:\d{1,3}[- ]day(?:s)?\s+trial|free trial|opening soon|coming soon|will be published|reserve your place)\b",
      "internal_jargon":r"\b(?:acquisition chains|commercial activation|qualification environment|technical qualification|qualified capacity|governed conversion|pre-adoption)\b"
    }
    for path in paths:
        s=(ROOT/path).read_text(encoding="utf-8")
        m=re.search(r"<main\b[\s\S]*?</main>",s,re.I);assert m,path
        raw=re.sub(r"<(?:script|style)\b[\s\S]*?</(?:script|style)>","",m.group(),flags=re.I)
        paras=[clean(x) for x in re.findall(r"<p\b[^>]*>([\s\S]*?)</p>",raw,re.I)]
        heads=[{"tag":t.lower(),"text":clean(x)} for t,x in re.findall(r"<(h[1-6])\b[^>]*>([\s\S]*?)</\1>",raw,re.I)]
        blocks=[{"tag":t.lower(),"text":clean(x)} for t,x in re.findall(r"<(p|li|h[1-6]|summary|figcaption)\b[^>]*>([\s\S]*?)</\1>",raw,re.I)]
        dups=[{"text":k,"count":v} for k,v in collections.Counter(x for x in paras if len(x)>=45).items() if v>1]
        for p in set(paras):
            if len(p)>=45:cross[p].append(path)
        anchors=[{"label":clean(x),"href":u} for u,x in re.findall(r'<a\b[^>]*\bhref="([^"]+)"[^>]*>([\s\S]*?)</a>',raw,re.I)]
        images=re.findall(r'<img\b[^>]*\bsrc="([^"]+)"',raw,re.I)
        text=clean(raw)
        flags={k:[b["text"] for b in blocks if re.search(p,b["text"],re.I)] for k,p in patterns.items()}
        rows.append({"page":path,"words":len(text.split()),"headings":heads,"blocks":blocks,"duplicateParagraphs":dups,"duplicateImages":[k for k,v in collections.Counter(images).items() if v>1],"flags":flags,"anchors":anchors,"inlineStyles":len(re.findall(r'\bstyle="',raw)),"terms":{k:len(re.findall(p,text,re.I)) for k,p in {"qualification":r"\bqualif(?:ication|ied|y|ying)\b","intended":r"\bintended\b","proposed":r"\bproposed\b","preview":r"\bpreview\b"}.items()}})
    recurring=sorted(({"text":k,"pages":v,"count":len(v)} for k,v in cross.items() if len(v)>1),key=lambda x:(-x["count"],x["text"]))
    pricing=(ROOT/"pricing.html").read_text(encoding="utf-8")
    founding=(ROOT/"founding-500.html").read_text(encoding="utf-8")
    plans=[]
    for card in re.findall(r'<article class="price-plan"[^>]*>[\s\S]*?</article>',pricing):
        plans.append({"title":clean(re.search(r"<h2\b[^>]*>([\s\S]*?)</h2>",card).group(1)),"price":clean(re.search(r'<div class="price-figure">([\s\S]*?)</div>',card).group(1)),"allowances":[clean(x) for x in re.findall(r"<li\b[^>]*>([\s\S]*?)</li>",card)],"foundingComparison":"founding-500.html?tier=" in card})
    selects={}
    for id in ("f500-tier","f500-wave"):
        m=re.search(r'<select\b[^>]*id="'+id+r'"[^>]*>([\s\S]*?)</select>',founding)
        selects[id]=[clean(x) for x in re.findall(r"<option\b[^>]*>([\s\S]*?)</option>",m.group(1))] if m else []
    report={"baseline":M["baseline"],"auditCommit":git("rev-parse","HEAD"),"publicDiff":[],"pages":len(rows),"words":sum(r["words"] for r in rows),"paragraphRepeatPages":[{"page":r["page"],"repeats":r["duplicateParagraphs"]} for r in rows if r["duplicateParagraphs"]],"duplicateImagePages":[{"page":r["page"],"images":r["duplicateImages"]} for r in rows if r["duplicateImages"]],"flagCounts":{k:sum(len(r["flags"][k]) for r in rows) for k in patterns},"plans":plans,"foundingSelects":selects,"recurringParagraphs":recurring,"scope":"Full authored main-content blocks and links; regex flags require contextual editorial review. Repeated paragraphs include legitimate shared notices."}
    (out/"narrative-audit.json").write_text(json.dumps({"summary":report,"pages":rows},indent=2,ensure_ascii=False),encoding="utf-8")
    print("WEB01_NARRATIVE_RESULT "+json.dumps({k:v for k,v in report.items() if k not in ("recurringParagraphs","paragraphRepeatPages")},ensure_ascii=False),flush=True)
    print("WEB01_REPEATS "+json.dumps([{"page":r["page"],"repeatedGroups":len(r["repeats"]),"extraOccurrences":sum(x["count"]-1 for x in r["repeats"]),"examples":r["repeats"][:2]} for r in report["paragraphRepeatPages"]],ensure_ascii=False),flush=True)
    print("WEB01_SHARED_PARAGRAPHS "+json.dumps([{**x,"pages":x["pages"][:5]} for x in recurring[:15]],ensure_ascii=False),flush=True)
if __name__=="__main__":main()

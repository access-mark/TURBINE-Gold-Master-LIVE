"""Read the original R24 retained render evidence without rerunning the browser matrix."""
import json
from pathlib import Path
from collections import Counter, defaultdict
root=Path("/tmp/r24-original")
files=sorted(root.rglob("render-report.json"))
if not files:raise SystemExit("No original evidence downloaded")
by_rule=defaultdict(lambda:{"observations":0,"nodeOccurrences":0,"examples":[],"targets":Counter()})
failures=[];rendered=0;scans=0;fonts=0;manual=Counter()
for f in files:
    d=json.loads(f.read_text())
    s=d["summary"]
    if s["source"]!="0d05eaafb4f9e8a0a2a116361af956b5a67115bc":raise ValueError("Wrong source in artifact "+str(f))
    rendered+=s["rendered"];scans+=s["axeScans"];fonts+=s["fontLoaded"]
    for row in d["rows"]:
        label={"page":row["page"],"theme":row["theme"],"viewport":row["viewport"]}
        nonaxe=[x for x in row["issues"] if x!="automated WCAG rule violations"]
        if nonaxe:failures.append({**label,"issues":nonaxe,"http":row["httpErrors"],"errors":row["errors"],"blocked":row["blockedRequests"]})
        m=row["metrics"]
        for k in ("smallTextCount","clippedTextCount","compactTargetsCount"):manual[k]+=m[k]
        for v in (row["axe"] or {}).get("violations",[]):
            r=by_rule[v["id"]];r["observations"]+=1;r["nodeOccurrences"]+=v["nodeCount"];r["impact"]=v["impact"];r["help"]=v["help"]
            for node in v["nodes"]:
                t=json.dumps(node["target"],ensure_ascii=True);r["targets"][t]+=1
                if len(r["examples"])<12:r["examples"].append({**label,"target":node["target"],"summary":node["summary"]})
report={"sourceRun":47452135950,"sourceCommit":"0d05eaafb4f9e8a0a2a116361af956b5a67115bc","artifacts":len(files),"rendered":rendered,"axeScans":scans,"fontLoaded":fonts,"manualReviewCounts":dict(manual),"nonAxeFailures":failures,"rules":{k:{**v,"targets":dict(v["targets"].most_common(25))} for k,v in by_rule.items()}}
Path("/tmp/r24-diagnostic.json").write_text(json.dumps(report,indent=2)+"\n")
print("R24_DIAGNOSTIC "+json.dumps({k:v for k,v in report.items() if k not in ("rules","nonAxeFailures")}))
for rule,v in report["rules"].items():print("R24_AXE_RULE "+json.dumps({"rule":rule,**v},ensure_ascii=True))
for failure in failures[:20]:print("R24_NON_AXE_FAILURE "+json.dumps(failure))

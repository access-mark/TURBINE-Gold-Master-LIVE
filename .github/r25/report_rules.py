"""Emit compact findings from the current R25 full render report."""
import json
from pathlib import Path
from collections import Counter
p=Path("/tmp/r25-evidence/render-report.json")
if not p.exists():raise SystemExit("No render report")
data=json.loads(p.read_text())
r=data["summary"]
rules=Counter()
targets=Counter()
examples={}
for row in data["rows"]:
    for v in (row["axe"] or {}).get("violations",[]):
        rules[v["id"]]+=1
        for n in v["nodes"]:
            targets[(v["id"],json.dumps(n["target"]))]+=1
            examples.setdefault(v["id"],{"page":row["page"],"theme":row["theme"],"target":n["target"],"summary":n["summary"]})
print("R25_RULE_RESULT "+json.dumps({"source":r["source"],"viewport":r["viewport"],"rendered":r["rendered"],"axeScans":r["axeScans"],"fontLoaded":r["fontLoaded"],"failureCount":len(r["failures"]),"rules":dict(rules),"targets":[{"rule":x[0],"target":x[1],"count":n} for x,n in targets.most_common(30)],"examples":examples},ensure_ascii=True))

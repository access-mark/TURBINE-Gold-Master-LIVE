"""Validate the exact final content candidate and fail-closed release ledger."""
import importlib.util,json,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
spec=importlib.util.spec_from_file_location("r40",ROOT/".github/r40/source_proof.py")
r40=importlib.util.module_from_spec(spec);spec.loader.exec_module(r40)
def main():
    r40.run(True)
    d=json.loads((ROOT/".github/r41/ACTIVATION_REGISTER.json").read_text())
    r40.require(d["publicBaseline"]==r40.BASE and d["repository"]=="access-mark/TURBINE-Gold-Master-LIVE","identity")
    r40.require(d["status"]=="PREVIEW_FREEZE_CANDIDATE","release claim")
    r40.require(d["authority"]=={"production":"NOT_GRANTED","liveRegistration":"HOLD","email":"HOLD","crm":"HOLD","indexing":"HOLD","analytics":"HOLD","campaign":"HOLD","payments":"HOLD","tenantProvisioning":"HOLD","incrementalSpend":"NOT_AUTHORISED"},"authority boundary")
    r40.require({p["id"]:p["status"] for p in d["packages"]}=={"R40":"CANDIDATE","R41":"CANDIDATE","R42":"HOLD","R43":"HOLD","R44":"HOLD","R45":"HOLD"},"package status")
    r40.require(d["currentClient"]["enabled"] is False and d["currentClient"]["apiBase"]==d["currentClient"]["privacyNoticeVersion"]=="","client hold")
    r40.require(not d["reuse"]["externalAI"] and not d["reuse"]["newPaidServices"],"cost hold")
    r40.require(all(p.get("required") for p in d["packages"] if p["status"]=="HOLD"),"missing external gate")
    out={"source":r40.git("rev-parse","HEAD").decode().strip(),"baseline":r40.BASE,"authority":d["authority"],"packages":d["packages"],"disposition":"PREVIEW_QUALIFICATION_ONLY"}
    Path("/tmp/r41-activation-receipt.json").write_text(json.dumps(out,indent=2)+"\n");print("R41_ACTIVATION_RESULT "+json.dumps(out),flush=True)
if __name__=="__main__":main()

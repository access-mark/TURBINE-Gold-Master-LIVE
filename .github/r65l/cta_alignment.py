"""Extend inherited CTA qualification with computed alignment of standard buttons."""
import importlib.util, json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
spec=importlib.util.spec_from_file_location("geometry",ROOT/".github/r65l/cta_geometry.py")
geo=importlib.util.module_from_spec(spec);spec.loader.exec_module(geo)
original=geo.measure
def measure(page,path,width,height):
    result=original(page,path,width,height)
    buttons=page.locator(".btn").evaluate_all("""els=>els.filter(e=>{
      const r=e.getBoundingClientRect(),s=getComputedStyle(e);
      return r.width>0&&r.height>0&&s.visibility==='visible'&&s.display!=='none';
    }).map(e=>{
      const s=getComputedStyle(e),r=e.getBoundingClientRect();
      const range=document.createRange();range.selectNodeContents(e);
      const text=range.getBoundingClientRect();
      return {label:e.textContent.trim(),top:s.paddingTop,bottom:s.paddingBottom,align:s.alignItems,
      justify:s.justifyContent,display:s.display,next:e.closest('.next-buttons')!==null,tile:e.closest('.tile')!==null,height:r.height,delta:Math.abs((text.top+text.bottom-r.top-r.bottom)/2),
      hasContent:text.width>0&&text.height>0};
    })""")
    for b in buttons:
        geo.require(b["top"]==b["bottom"] and b["align"]=="center" and b["justify"]=="center" and b["display"] in ("flex","inline-flex") and b["height"]>=43.5,
                    "standard button alignment: "+path+" "+json.dumps(b))
    for b in buttons:
        if b["next"] or b["tile"]:
            geo.require(b["hasContent"] and b["delta"]<=3.5,"narrative/card CTA text centre: "+path+" "+json.dumps(b))
    if path=="trade-partnerships.html":
        for label in ("Explore sponsored onboarding","Explore commercial governance"):
            found=[b for b in buttons if b["label"].startswith(label)]
            geo.require(len(found)==1 and found[0]["hasContent"] and found[0]["delta"]<=3.5,
                        "reported CTA text centre: "+label+" "+json.dumps(found))
    print("R65B_BUTTON_ALIGNMENT "+json.dumps({"page":path,"viewport":[width,height],"buttons":len(buttons)}),flush=True)
    return result
geo.measure=measure
if __name__=="__main__":geo.main()

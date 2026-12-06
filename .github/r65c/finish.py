"""R65C: preserve all CTA assertions and verify computed satin finish in both themes."""
import importlib.util, json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
spec=importlib.util.spec_from_file_location("alignment",ROOT/".github/r65b/alignment.py")
alignment=importlib.util.module_from_spec(spec);spec.loader.exec_module(alignment)
geo=alignment.geo
original=geo.measure
def measure(page,path,width,height):
    result=original(page,path,width,height)
    data=page.evaluate("""()=>{
      const sels=['.tile','.industry-card','.journey-step','.entry-grid a','.stage-card','.belief-card','.screen','.price-plan','.callout','.aside[data-chapters].chapter-neural'];
      const elements=[...new Set(sels.flatMap(s=>[...document.querySelectorAll(s)]))].filter(e=>{
        const r=e.getBoundingClientRect(),s=getComputedStyle(e);
        return r.width>0&&r.height>0&&s.visibility==='visible'&&s.display!=='none';
      });
      return {body:getComputedStyle(document.body).backgroundImage,theme:document.documentElement.dataset.theme,
        items:elements.map(e=>{const s=getComputedStyle(e);return {class:e.className,gradient:s.backgroundImage,shadow:s.boxShadow}})};
    }""")
    geo.require("linear-gradient" in data["body"],"page edge finish missing "+path)
    for item in data["items"]:
        geo.require("linear-gradient" in item["gradient"] and "inset" in item["shadow"],
                    "surface finish missing "+path+" "+json.dumps(item))
    print("R65C_FINISH "+json.dumps({"page":path,"viewport":[width,height],"surfaces":len(data["items"]),"theme":data.get("theme")}),flush=True)
    return result
geo.measure=measure
if __name__=="__main__":geo.main()

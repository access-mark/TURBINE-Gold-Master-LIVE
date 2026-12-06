"""R22 read-only SEO qualification. Does not rewrite site files or change indexing."""
from pathlib import Path
from collections import Counter, defaultdict, deque
from html.parser import HTMLParser
from urllib.parse import urlsplit, unquote
import json
import re
import sys
import xml.etree.ElementTree as ET

ROOT=Path(__file__).resolve().parents[2]
ORIGIN="https://www.turbine-os.com"
NS={"s":"http://www.sitemaps.org/schemas/sitemap/0.9"}
class Document(HTMLParser):
    def __init__(self, text):
        super().__init__(convert_charrefs=True)
        self.ids=[];self.links=[];self.main_links=[];self.images=[];self.meta=defaultdict(list);self.canon=[];self.title=[];self.schemas=[];self.h1=0;self.main=0;self._title=False;self._json=False;self._buf=[];self._belief=False;self._p=False;self._para=[];self.role_paragraphs=[]
        self.feed(text)
        self.close()
    def handle_starttag(self,t,attrs):
        a=dict(attrs)
        if a.get("id"):self.ids.append(a["id"])
        if t=="main":self.main+=1
        if t=="h1":self.h1+=1
        if t=="title":self._title=True
        if t=="meta":
            for key in ("name","property"):
                if a.get(key):self.meta[a[key]].append(a.get("content",""))
        if t=="link" and a.get("rel")=="canonical":self.canon.append(a.get("href"))
        if t=="a" and "href" in a:
            self.links.append(a["href"])
            if self.main:self.main_links.append(a["href"])
        if t=="img":self.images.append(a)
        if t=="script" and a.get("type")=="application/ld+json":self._json=True;self._buf=[]
        if t=="ol" and "belief-grid" in a.get("class","").split():self._belief=True
        if t=="p" and self._belief:self._p=True;self._para=[]
    handle_startendtag=handle_starttag
    def handle_endtag(self,t):
        if t=="main":self.main-=1
        if t=="title":self._title=False
        if t=="script" and self._json:
            self.schemas.append("".join(self._buf));self._json=False
        if t=="p" and self._p:
            self.role_paragraphs.append("".join(self._para).strip());self._p=False
        if t=="ol" and self._belief:self._belief=False
    def handle_data(self,d):
        if self._title:self.title.append(d)
        if self._json:self._buf.append(d)
        if self._p:self._para.append(d)

def resolve(page,href):
    u=urlsplit(href)
    if u.scheme and u.scheme not in ("http","https"):return None
    if u.netloc and u.netloc!="www.turbine-os.com":return None
    if u.netloc or u.path.startswith("/"):p=ROOT/unquote(u.path.lstrip("/"))
    elif not u.path:p=ROOT/page
    else:p=(ROOT/page).parent/unquote(u.path)
    try:target=p.resolve().relative_to(ROOT).as_posix()
    except ValueError:return ("!outside",u.fragment)
    if (ROOT/target).is_dir():target=(target.rstrip("/")+"/index.html") if target!="." else "index.html"
    return target,unquote(u.fragment)

def main():
    pages={p.relative_to(ROOT).as_posix():Document(p.read_text(encoding="utf-8")) for p in ROOT.rglob("*.html") if not any(x.startswith(".") for x in p.relative_to(ROOT).parts)}
    plan=json.loads((ROOT/".github/r58/INDEXING_RELEASE_PLAN.json").read_text())
    intent=json.loads((ROOT/".github/r58/SEARCH_INTENT_REGISTER.json").read_text())
    eligible={x["path"]:x["url"] for g in plan["groups"].values() for x in g}
    held={x["path"] for x in plan["held"]}
    issues=[];titles=defaultdict(list);descs=defaultdict(list);edges=defaultdict(set);contextual=defaultdict(set);role_paras=[];links=0;image_count=0;missing_dimensions=[];empty_alts=0
    assert len(pages)==100 and len(eligible)==93 and len(held)==7 and not set(eligible)&held and set(pages)==set(eligible)|held
    assert set(pages)=={x["path"] for x in intent["pages"]}
    assert len({x["primaryQueryHypothesis"] for x in intent["pages"]})==100
    for p,d in sorted(pages.items()):
        title="".join(d.title).strip();desc=d.meta["description"]
        expected=ORIGIN+("/" if p=="index.html" else "/"+p)
        canonical=ORIGIN+"/occupations.html" if p=="occupation.html" else expected
        if d.canon!=[canonical]:issues.append([p,"canonical",d.canon])
        if d.meta["robots"]!=["noindex, follow"]:issues.append([p,"indexing hold",d.meta["robots"]])
        if not title or len(desc)!=1 or not desc[0]:issues.append([p,"title or description"]);continue
        titles[title.casefold()].append(p);descs[desc[0].casefold()].append(p)
        if d.meta["og:title"]!=[title] or d.meta["twitter:title"]!=[title] or d.meta["og:description"]!=desc or d.meta["twitter:description"]!=desc:issues.append([p,"social metadata mismatch"])
        if d.h1!=1 or len(set(d.ids))!=len(d.ids):issues.append([p,"heading or duplicate id"])
        try:
            objects=[]
            for s in d.schemas:
                v=json.loads(s);objects+=v.get("@graph",[v])
            web=[x for x in objects if x.get("@type")=="WebPage"]
            if len(web)!=1 or web[0].get("name")!=title or web[0].get("description")!=desc[0]:issues.append([p,"WebPage schema mismatch"])
        except (ValueError,TypeError,AttributeError):issues.append([p,"invalid schema"])
        for href in d.links:
            try:r=resolve(p,href)
            except ValueError:issues.append([p,"invalid href",href]);continue
            if r is None:continue
            links+=1;target,frag=r
            if target=="!outside" or not (ROOT/target).is_file():issues.append([p,"missing local link",href]);continue
            if target in pages:
                if target!=p:edges[p].add(target)
                if frag and frag not in pages[target].ids:issues.append([p,"missing fragment",href])
        for href in d.main_links:
            try:r=resolve(p,href)
            except ValueError:continue
            if r and r[0] in pages and r[0]!=p:contextual[p].add(r[0])
        for img in d.images:
            image_count+=1
            if "alt" not in img:issues.append([p,"missing alt",img.get("src")])
            elif not img["alt"].strip():empty_alts+=1
            if not img.get("width") or not img.get("height"):missing_dimensions.append({"page":p,"src":img.get("src")})
        if p.startswith("roles/"):
            if len(d.role_paragraphs)!=5:issues.append([p,"role workflow paragraph count",len(d.role_paragraphs)])
            role_paras.extend((p,x) for x in d.role_paragraphs)
    for k,v in titles.items():
        if len(v)>1:issues.append(["duplicate title",v])
    for k,v in descs.items():
        if len(v)>1:issues.append(["duplicate description",v])
    rp=defaultdict(list)
    for p,x in role_paras:rp[" ".join(x.casefold().split())].append(p)
    if len(role_paras)!=145 or len(rp)!=145:issues.append(["role content uniqueness",len(role_paras),len(rp)])
    if not all(rp):issues.append(["empty role paragraph"])
    dist={"index.html":0};queue=deque(dist)
    while queue:
        p=queue.popleft()
        for q in edges[p]:
            if q not in dist:dist[q]=dist[p]+1;queue.append(q)
    orphan=[p for p in eligible if p not in dist]
    if orphan:issues.append(["unreachable proposed indexable pages",orphan])
    current=[]
    for name in ("sitemap-core.xml","sitemap-industries.xml","sitemap-occupations.xml"):
        current.extend(x.text for x in ET.parse(ROOT/name).findall("s:url/s:loc",NS))
    held_sitemap=[p for p in plan["held"] if p["url"] in current]
    # The two new pages remain held from public sitemap publication.
    if set(eligible.values())-set(current)!={ORIGIN+"/enterprise.html",ORIGIN+"/trade-partnerships.html"}:issues.append(["unexpected preview/proposed sitemap delta",sorted(set(eligible.values())-set(current))])
    if any(ORIGIN+"/"+x in current for x in ("enterprise.html","trade-partnerships.html")):issues.append(["preview sitemap publication not authorised"])
    if len(current)!=len(set(current)):issues.append(["duplicate current sitemap URLs"])
    if "enabled:false" not in (ROOT/"founding-registration.js").read_text():issues.append(["registration not closed"])
    report={"pages":len(pages),"uniqueTitles":len(titles),"uniqueDescriptions":len(descs),"roleWorkflowParagraphs":len(role_paras),"uniqueRoleWorkflowParagraphs":len(rp),"localLinks":links,"proposedIndexable":len(eligible),"held":len(held),"currentSitemapUrls":len(current),"currentSitemapHeldPaths":[x["path"] for x in held_sitemap],"reachableProposedIndexable":len(eligible)-len(orphan),"maxLinkDepth":max((dist[p] for p in eligible if p in dist),default=0),"depthHistogram":dict(Counter(dist[p] for p in eligible if p in dist)),"contextualEdges":sum(map(len,contextual.values())),"imageOccurrences":image_count,"emptyAltOccurrencesReviewOnly":empty_alts,"imageDimensionsMissingReviewOnly":len(missing_dimensions),"issues":issues}
    print("R58_SEO_RESULT "+json.dumps(report,ensure_ascii=True),flush=True)
    print("R46_IMAGE_DIMENSION_REVIEW "+json.dumps(missing_dimensions[:30],ensure_ascii=True),flush=True)
    print("R46_LINK_DEPTH "+json.dumps({p:dist.get(p) for p in sorted(eligible)}),flush=True)
    print("R46_RELEASE_HOLD No production sitemap or robots changes. Search Console ownership, public HTTP/TLS, content and browser qualification, and explicit indexing approval remain outstanding.",flush=True)
    if issues:sys.exit(1)
if __name__=="__main__":main()

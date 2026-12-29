"""Small visual retrieval comparison with and without rendered-page descriptions."""
import json
from .api import Search
from .corpus import build,ROOT
QUERIES=[
 ("What does the three-dimensional bowl and contour projection show about the successive points moving downward?",10),
 ("In the three-column parabola comparison, why does alpha 1.20 diverge?",16),
 ("How does the step-size 0.3 contour map show increasing objective values?",31),
 ("What do the three elliptical contour diagrams show about the step sizes?",32),
 ("Why does the path repeatedly cross the narrow valley in the elongated contour plots?",35),
]
def main():
    rows,_=build()
    real=[r for r in rows if r["topic"]=="optimization"]
    target=next((ROOT/"materials"/"optimization").glob("Lecture 3 *")).relative_to(ROOT/"materials").as_posix()
    baseline=Search([r for r in real if not r["id"].endswith(":visual")])
    augmented=Search(real)
    report={}
    for name,idx in [("text_only",baseline),("text_and_visual_descriptions",augmented)]:
        result=[]
        for q,p in QUERIES:
            hits=idx.retrieve(q,3)
            result.append({"query":q,"target_page":p,"target_doc":target,"returned_pages":[[h.doc,h.page] for h in hits],"hit_at_1":bool(hits and hits[0].page==p and hits[0].doc==target),"hit_at_3":any(h.page==p and h.doc==target for h in hits),"visual_description_in_top3":any(h.text.startswith("[Visual description;") for h in hits)})
        report[name]={"n":len(result),"hit_at_1":sum(x["hit_at_1"] for x in result)/len(result),"hit_at_3":sum(x["hit_at_3"] for x in result)/len(result),"queries":result}
    assert any(x["visual_description_in_top3"] for x in report["text_and_visual_descriptions"]["queries"])
    report["warning"]="Exploratory, five assistant-authored queries based on reviewed diagrams; not independent performance evidence."
    (ROOT/"outputs/visual_retrieval_comparison.json").write_text(json.dumps(report,indent=2),encoding="utf8")
    print(json.dumps({k:{m:v[m] for m in ("n","hit_at_1","hit_at_3")} for k,v in report.items() if isinstance(v,dict)},indent=2))
if __name__=="__main__":main()

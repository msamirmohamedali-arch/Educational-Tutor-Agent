"""Small exploratory benchmark on real lecture pages (manual page labels)."""
import json,os
from fastapi.testclient import TestClient
from .api import create_app
from .corpus import ROOT
QUESTIONS=[
("What is the goal of optimization in terms of cost and benefit?",[2]),
("Which dimensions give the largest rectangular area from a fixed piece of wire?",[6,24]),
("What is the travelling salesman problem?",[8,9]),
("What do the objective function, decision variables and feasible set mean?",[16,19]),
("Compare integer linear programming and quadratic programming.",[18]),
("How are inequality and equality constraints represented in the general optimization problem?",[19]),
("What is the difference between a strong local minimizer and a weak local minimizer?",[20]),
("How are gradient based and non gradient based methods grouped?",[17])
]
GD_QUESTIONS=[
("In which direction is the directional derivative lowest?",[2]),
("Why is steepest descent called a first-order algorithm?",[8]),
("What information is needed to start gradient descent?",[9,12]),
("How does the steepest descent algorithm update the current point?",[10,11,15]),
("What happens if the step size is too large or too small?",[13,16,25,32]),
("How can the choice of initial point affect finding a minimum?",[12]),
("Why do negative gradient directions oscillate and make zigzagging steps?",[24,35]),
("What can happen near a local minimum when the gradient vanishes?",[23])
]
def main():
    method=os.getenv("RAG_METHOD","tfidf")
    details=[]
    with TestClient(create_app(method=method)) as client:
        for topic,query,pages in [("optimization",q,p) for q,p in QUESTIONS]+[("gradient_descent",q,p) for q,p in GD_QUESTIONS]:
            response=client.post("/retrieve",json={"query":query,"topic":topic,"k":5})
            response.raise_for_status()
            chunks=response.json()["chunks"]
            assert all(set(c)=={"doc","page","text","score"} for c in chunks)
            target=next((ROOT/"materials"/"optimization").glob("Lecture 1-*" if topic=="optimization" else "Lecture 3 *")).relative_to(ROOT/"materials").as_posix()
            retrieved=[(c["doc"],c["page"]) for c in chunks]
            pages=[(target,p) for p in pages]
            item={"topic":topic,"query":query,"relevant_pages":pages,"retrieved_pages":retrieved}
            for k in (1,3,5):
                hit=bool(set(pages)&set(retrieved[:k]));item[f"hit@{k}"]=float(hit)
                item[f"recall@{k}"]=len(set(pages)&set(retrieved[:k]))/len(pages)
            item["mrr@5"]=next((1/(i+1) for i,p in enumerate(retrieved) if p in pages),0)
            details.append(item)
        assert client.post("/retrieve",json={"query":"What is BFS?","topic":"graph_traversal","k":3}).status_code==503
        assert client.post("/retrieve",json={"query":" ","topic":"optimization","k":3}).status_code==422
        assert client.post("/retrieve",json={"query":"x","topic":"optimization","k":0}).status_code==422
        sample=client.post("/retrieve",json={"query":"What is integer linear programming?","topic":"optimization","k":1}).json()
    metrics={k:round(sum(d[k] for d in details)/len(details),4) for k in details[0] if "@" in k}
    by_topic={topic:{k:round(sum(d[k] for d in details if d["topic"]==topic)/sum(d["topic"]==topic for d in details),4) for k in metrics} for topic in ["optimization","gradient_descent"]}
    report={"method":method,"n":len(details),"metrics":metrics,"by_topic":by_topic,"details":details,"warning":"Small manually labelled pilot with target pages from two lectures in a nine-lecture collection, not a final independent benchmark. Relevance labels may be incomplete."}
    out=ROOT/"outputs";out.mkdir(exist_ok=True)
    (out/f"evaluation_{method}.json").write_text(json.dumps(report,indent=2),encoding="utf8")
    (out/f"api_example_{method}.json").write_text(json.dumps(sample,indent=2,ensure_ascii=False),encoding="utf8")
    print(json.dumps({"method":method,"n":len(details),"metrics":metrics,"by_topic":by_topic,"api_tests":"PASS"},indent=2))
if __name__=="__main__":main()

"""After independent review fills A1..A3 and B1..B3, calculate real scores."""
import csv,json
from pathlib import Path
from lora_common import OUT,write_json

def main():
    key=json.loads((OUT/"rubric_key.json").read_text(encoding="utf-8"))
    with (OUT/"blind_rubric.csv").open(encoding="utf-8-sig",newline="") as f:
        rows=list(csv.DictReader(f))
    assert len(rows)==len(key) and {r["id"] for r in rows}==set(key)
    scores={"base":0,"finetuned":0}
    for r in rows:
        for label in ("A","B"):
            for i in range(1,4):
                v=r[f"{label}{i}"].strip()
                if v not in ("0","1"):
                    raise ValueError(f"Unscored or invalid criterion: {r['id']} {label}{i}")
                scores[key[r["id"]][label]]+=int(v)
    maximum=len(rows)*3
    report={"questions":len(rows),"max_points":maximum,"points":scores,
            "percent":{k:round(100*v/maximum,2) for k,v in scores.items()}}
    write_json(OUT/"rubric_scores.json",report)
    print(json.dumps(report,indent=2))

if __name__=="__main__":
    main()

"""Validate the reviewed dataset without needing PyTorch."""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
FILES = ("train_reviewed.jsonl", "validation_reviewed.jsonl", "test_benchmark.jsonl")

def read_jsonl(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8-sig").splitlines() if line.strip()]

def load_data():
    train, val, test = [read_jsonl(DATA / name) for name in FILES]
    if [len(train), len(val), len(test)] != [66, 18, 20]:
        raise ValueError("Unexpected counts; use the reviewed pilot dataset.")
    for row in train + val:
        assert row["reviewed"] and len(row["messages"]) == 3
        assert [m["role"] for m in row["messages"]] == ["system", "user", "assistant"]
        assert all(m["content"].strip() for m in row["messages"])
    for row in test:
        assert row["reference_answer"].strip() and len(row["rubric"]) == 3
    system = train[0]["messages"][0]["content"]
    assert all(r["messages"][0]["content"] == system for r in train + val)
    groups = [{r["topic"] for r in rows} for rows in (train, val, test)]
    assert not any(groups[i] & groups[j] for i,j in ((0,1),(0,2),(1,2)))
    normalize=lambda x:" ".join(x.casefold().split())
    qs=[normalize(r["messages"][1]["content"]) for r in train+val]+[normalize(r["question"]) for r in test]
    assert len(set(qs))==len(qs)
    assert len({r["id"] for r in train+val+test})==len(train+val+test)
    return train,val,test,system

def hashes():
    return {f: hashlib.sha256((DATA/f).read_bytes()).hexdigest() for f in FILES}

if __name__ == "__main__":
    train,val,test,system=load_data()
    print(f"PASS: train={len(train)} validation={len(val)} test={len(test)}")
    print("PASS: reviewed schema, assigned-topic separation, exact duplicate check")
    print("No GPU training has been performed by this check.")

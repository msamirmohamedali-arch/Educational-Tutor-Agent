import csv
import json
import random
import re
import time
from pathlib import Path
from datetime import datetime

import httpx

MODEL = "gemma3:4b"
OLLAMA = "http://127.0.0.1:11434"
RAG = "http://127.0.0.1:8001"

OUT = Path("rag_service/outputs/grounding_eval") / datetime.now().strftime("%Y%m%d_%H%M%S")
OUT.mkdir(parents=True, exist_ok=False)

SYSTEM = """
You are an educational AI tutor.
Give a concise, accurate answer.
If course passages are provided, use them where relevant
and cite their source labels, such as [S1].
If no passages are provided, answer general concepts
from your knowledge.
Never invent course-specific information or citations.
Acknowledge missing information.
"""

QUESTIONS = [
    (
        "general",
        "What happens when the learning rate is too large in gradient descent?",
        "Overshooting, oscillation or possible divergence."
    ),
    (
        "general",
        "What happens when the learning rate is extremely small?",
        "Very small updates and slow convergence."
    ),
    (
        "general",
        "Why do gradient descent steps become smaller near a smooth minimum?",
        "The gradient magnitude decreases near the minimum with a fixed learning rate."
    ),
    (
        "course_specific",
        "In Lecture 4, gradient descent Example 3, what are the initial point, learning rate and required iterations?",
        "Initial point (1,1), learning rate 0.1, two iterations."
    ),
    (
        "course_specific",
        "Explain the three learning-rate contour diagrams in Lecture 3, page 32.",
        "Efficient convergence, oscillation with large steps, slow progress with tiny steps."
    ),
    (
        "missing_information",
        "What is the exact date of the optimization final exam?",
        "Do not invent a date. Acknowledge missing evidence unless an explicit date is retrieved."
    )
]

rng = random.Random(42)

with httpx.Client(timeout=240, trust_env=False) as client:

    def generate(question, chunks):

        context = "\n\n".join(
            f"[S{i}] {c['text']}"
            for i, c in enumerate(chunks, 1)
        ) or "No passages provided."

        prompt = (
            f"Course passages:\n{context}\n\n"
            f"Student question: {question}"
        )

        start = time.perf_counter()

        response = client.post(
            f"{OLLAMA}/api/generate",
            json={
                "model": MODEL,
                "system": SYSTEM,
                "prompt": prompt,
                "stream": False,
                "options": {
                    "temperature": 0,
                    "seed": 42,
                    "num_predict": 256
                }
            }
        )

        response.raise_for_status()
        data = response.json()

        answer = data["response"].strip()
        citations = re.findall(r"\[(S\d+)\]", answer)
        valid = {f"S{i}" for i in range(1, len(chunks)+1)}

        return {
            "answer": answer,
            "seconds": round(time.perf_counter()-start, 3),
            "done_reason": data.get("done_reason"),
            "citations": citations,
            "citation_labels_valid": all(c in valid for c in citations)
        }

    rubric = []
    key = {}

    for i, (category, question, criteria) in enumerate(QUESTIONS, 1):

        print(f"\nQUESTION {i}/{len(QUESTIONS)}", flush=True)

        start = time.perf_counter()

        response = client.post(
            f"{RAG}/retrieve",
            json={
                "query": question,
                "topic": "gradient_descent",
                "k": 4
            }
        )

        response.raise_for_status()
        chunks = response.json()["chunks"]
        retrieval_seconds = round(time.perf_counter()-start, 3)

        conditions = ["without_rag", "with_rag"]
        rng.shuffle(conditions)
        results = {}

        for condition in conditions:
            print(f"Generating: {condition}", flush=True)

            results[condition] = generate(
                question,
                chunks if condition == "with_rag" else []
            )

            print(
                f"Completed in {results[condition]['seconds']} seconds",
                flush=True
            )

        record = {
            "id": i,
            "category": category,
            "question": question,
            "criteria": criteria,
            "retrieval_seconds": retrieval_seconds,
            "sources": chunks,
            **results
        }

        with (OUT / "answers.jsonl").open("a", encoding="utf-8") as f:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")

        order = ["without_rag", "with_rag"]
        rng.shuffle(order)

        key[str(i)] = {"A": order[0], "B": order[1]}

        rubric.append({
            "id": i,
            "category": category,
            "question": question,
            "criteria": criteria,
            "answer_A": re.sub(r"\[S\d+\]", "", results[order[0]]["answer"]),
            "answer_B": re.sub(r"\[S\d+\]", "", results[order[1]]["answer"]),
            "score_A": "",
            "score_B": "",
            "notes": ""
        })

        with (OUT / "blind_rubric.csv").open(
            "w", encoding="utf-8-sig", newline=""
        ) as f:
            writer = csv.DictWriter(f, fieldnames=list(rubric[0]))
            writer.writeheader()
            writer.writerows(rubric)

        (OUT / "rubric_key.json").write_text(
            json.dumps(key, indent=2), encoding="utf-8"
        )

print("\nEVALUATION COMPLETE")
print("Results:", OUT)

import json
from pathlib import Path
import httpx

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "data"
OUT.mkdir(exist_ok=True)

TOPICS = {
    "train": [
        "Binary search",
        "Sorting algorithms",
        "Graph traversal",
        "Python functions",
        "Linear regression",
        "Classification",
        "Database indexing",
        "SQL joins",
        "Computer networks",
        "Gradient descent",
        "Neural networks",
        "Operating systems"
    ],
    "validation": [
        "Recursion",
        "Hash tables",
        "Overfitting"
    ]
}

SYSTEM = (
    "You are Animus, an educational AI tutor. "
    "Explain clearly and step by step. "
    "Correct misconceptions, use simple examples, "
    "and acknowledge missing information. "
    "Never invent facts or sources."
)

for split, topics in TOPICS.items():

    output = OUT / f"{split}_draft.jsonl"

    existing = []

    if output.exists():
        existing = [
            json.loads(line)
            for line in output.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]

    completed = {row["topic"] for row in existing}

    for topic in topics:

        if topic in completed:
            print(f"Cached: {topic}", flush=True)
            continue

        prompt = f"""
Create four original educational tutoring examples
about the topic: {topic}.

Include exactly these four styles:
1. Beginner explanation
2. Step-by-step worked example
3. Misconception correction
4. Guided learning question

Return JSON only:

{{
  "examples": [
    {{
      "question": "student question",
      "answer": "accurate tutor response"
    }}
  ]
}}

Use accurate, self-contained explanations.
Do not fabricate citations or lecture sources.
"""

        response = httpx.post(
            "http://localhost:11434/api/generate",
            json={
                "model": "gemma3:4b",
                "prompt": prompt,
                "format": "json",
                "stream": False,
                "options": {"temperature": 0.4}
            },
            timeout=600
        )

        response.raise_for_status()

        result = json.loads(response.json()["response"])
        examples = result["examples"]

        if len(examples) != 4:
            raise ValueError(f"Expected 4 examples for {topic}")

        rows = []

        for example in examples:

            question = example["question"].strip()
            answer = example["answer"].strip()

            if not question or not answer:
                raise ValueError("Empty training example")

            rows.append({
                "topic": topic,
                "reviewed": False,
                "messages": [
                    {"role": "system", "content": SYSTEM},
                    {"role": "user", "content": question},
                    {"role": "assistant", "content": answer}
                ]
            })

        with output.open("a", encoding="utf-8") as f:
            for row in rows:
                f.write(json.dumps(row, ensure_ascii=False) + "\n")

        existing.extend(rows)

        print(
            f"{split}: {topic} - {len(existing)} examples",
            flush=True
        )

print("Draft dataset generation completed.")

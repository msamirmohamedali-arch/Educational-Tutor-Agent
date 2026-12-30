import hashlib
import json
import argparse
import subprocess
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

DEFAULTS = {
    "qlora_v1_192": "fine_tuning/results/scores_192.json",
    "qlora_v1_512": "fine_tuning/results/scores_512.json",
    "qlora_v2": "fine_tuning/v2/results/rubric_scores.json",
    "grader_v1": "quiz_service/results/grading_evaluation_v1.json",
    "grader_v2": "quiz_service/results/grading_evaluation_v2.json",
    "retrieval": "docs/retrieval-evaluation.md",
    "grounded_llm": "docs/grounded-llm-evaluation.md"
}

parser = argparse.ArgumentParser()
parser.add_argument("--name")
parser.add_argument("--result")
parser.add_argument("--run-commit")
args = parser.parse_args()

if bool(args.name) != bool(args.result):
    parser.error("--name and --result must be provided together")

sources = (
    {args.name: args.result}
    if args.result else DEFAULTS
)

commit = subprocess.check_output(
    ["git", "rev-parse", "HEAD"],
    cwd=ROOT, text=True
).strip()

records = []

for name, relative_path in sources.items():
    path = ROOT / relative_path

    if not path.is_file():
        print("MISSING:", relative_path)
        continue

    raw = path.read_bytes()

    record = {
        "experiment": name,
        "source": relative_path,
        "sha256": hashlib.sha256(raw).hexdigest(),
        "run_commit": args.run_commit,
        "recorded_at": datetime.now(timezone.utc).isoformat()
    }

    if path.suffix == ".json":
        record["results"] = json.loads(
            raw.decode("utf-8-sig")
        )
    else:
        record["results_document"] = relative_path

    records.append(record)
    print("TRACKED:", name)

if not records:
    raise SystemExit("No experiment results found")

out = ROOT / "deploy" / "reports"
out.mkdir(parents=True, exist_ok=True)

report = {
    "collection_commit": commit,
    "record_type": "imported_results",
    "experiment_count": len(records),
    "experiments": records
}

stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
destination = out / f"experiments_{stamp}.json"

destination.write_text(
    json.dumps(report, indent=2, ensure_ascii=False),
    encoding="utf-8"
)

print("Experiments tracked:", len(records))
print("Saved:", destination)

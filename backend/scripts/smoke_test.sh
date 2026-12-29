#!/usr/bin/env bash
# End-to-end check: start the API, walk one student through the whole journey,
# print every response and fail loudly if any of it does not match the contract.
#
#   bash backend/scripts/smoke_test.sh                 # in-memory store
#   DATABASE_URL=postgresql://... bash backend/scripts/smoke_test.sh
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
PORT="${PORT:-8123}"
BASE="http://127.0.0.1:${PORT}/api/v1"
LOG="${LOG:-/tmp/tutor_smoke_server.log}"
STUDENT="${STUDENT:-s_smoke_$(date +%s)}"
cd "$ROOT"
export PYTHONPATH="$ROOT:$ROOT/backend"
export CHECKPOINT_PATH="${CHECKPOINT_PATH:-/tmp/tutor_smoke_checkpoints.sqlite}"

pass=0
fail=0

server_pid=""
cleanup() {
  if [ -n "$server_pid" ] && kill -0 "$server_pid" 2>/dev/null; then
    kill "$server_pid" 2>/dev/null || true
    wait "$server_pid" 2>/dev/null || true
  fi
}
trap cleanup EXIT

if ! curl -sf "${BASE}/health" >/dev/null 2>&1; then
  echo "== starting the API on port ${PORT} (log: ${LOG})"
  python3 -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port "$PORT" >"$LOG" 2>&1 &
  server_pid=$!
  for _ in $(seq 1 60); do
    curl -sf "${BASE}/health" >/dev/null 2>&1 && break
    sleep 0.5
  done
fi

check() {  # check <description> <json> <python expression over d>
  local label="$1" body="$2" expr="$3"
  if BODY="$body" python3 -c "
import json, os, sys
d = json.loads(os.environ['BODY'])
sys.exit(0 if ($expr) else 1)
"; then
    echo "PASS  $label"
    pass=$((pass + 1))
  else
    echo "FAIL  $label"
    echo "      body: $body"
    fail=$((fail + 1))
  fi
}

echo
echo "== GET /health"
health=$(curl -sf "${BASE}/health")
echo "$health"
check "health reports ok" "$health" "d == {'status': 'ok'}"

echo
echo "== POST /ask  (retrieval + answer)"
ask=$(curl -sf -X POST "${BASE}/ask" -H 'Content-Type: application/json' \
  -d "{\"student_id\": \"${STUDENT}\", \"topic\": \"sorting\", \"message\": \"How does bubble sort work?\"}")
echo "$ask" | python3 -m json.tool
check "ask returns an answer" "$ask" "d['answer'].strip() and d['trace_id'].startswith('t_')"
check "ask returns course sources" "$ask" "len(d['sources']) > 0 and d['sources'][0]['doc']"

echo
echo "== POST /ask  (follow-up in the same thread)"
follow=$(curl -sf -X POST "${BASE}/ask" -H 'Content-Type: application/json' \
  -d "{\"student_id\": \"${STUDENT}\", \"topic\": \"sorting\", \"message\": \"and merge sort?\"}")
echo "$follow" | python3 -m json.tool
check "follow-up is answered" "$follow" "d['answer'].strip()"

echo
echo "== POST /quiz/generate"
quiz=$(curl -sf -X POST "${BASE}/quiz/generate" -H 'Content-Type: application/json' \
  -d "{\"student_id\": \"${STUDENT}\", \"topic\": \"sorting\", \"difficulty\": \"medium\", \"count\": 3}")
echo "$quiz" | python3 -m json.tool
check "three questions returned" "$quiz" "len(d['questions']) == 3"
check "the student view hides answers and rubrics" "$quiz" "all(set(q) == {'question_id','topic','subtopic','difficulty','type','prompt','options','origin'} for q in d['questions'])"
check "a taught topic is labelled as the template bank" "$quiz" "all(q['origin'] == 'template_bank' for q in d['questions'])"

qid=$(echo "$quiz" | python3 -c "import json,sys; print(json.load(sys.stdin)['questions'][0]['question_id'])")

echo
echo "== POST /quiz/submit  (weak answer)"
weak=$(curl -sf -X POST "${BASE}/quiz/submit" -H 'Content-Type: application/json' \
  -d "{\"student_id\": \"${STUDENT}\", \"question_id\": \"${qid}\", \"answer\": \"the array gets more sorted each pass\"}")
echo "$weak" | python3 -m json.tool
check "score equals the sum of criteria points" "$weak" "d['score'] == sum(c['points_awarded'] for c in d['criteria_results'])"
check "is_correct follows the 70% rule" "$weak" "d['is_correct'] == (d['score'] >= 0.7 * d['max_score'])"

echo
echo "== POST /quiz/submit  (full reference answer)"
q2=$(curl -sf -X POST "${BASE}/quiz/generate" -H 'Content-Type: application/json' \
  -d "{\"student_id\": \"${STUDENT}\", \"topic\": \"gradient_descent\", \"difficulty\": \"easy\", \"count\": 1}")
qid2=$(echo "$q2" | python3 -c "import json,sys; print(json.load(sys.stdin)['questions'][0]['question_id'])")
strong=$(curl -sf -X POST "${BASE}/quiz/submit" -H 'Content-Type: application/json' \
  -d "{\"student_id\": \"${STUDENT}\", \"question_id\": \"${qid2}\", \"answer\": \"The gradient is 2w. The update is w - learning_rate * gradient, so w_new = w - learning_rate * 2w.\"}")
echo "$strong" | python3 -m json.tool
check "a real attempt is graded" "$strong" "d['score'] >= 0 and d['feedback']"

echo
echo "== GET /students/{id}/progress"
progress=$(curl -sf "${BASE}/students/${STUDENT}/progress")
echo "$progress" | python3 -m json.tool
check "mastery moved for both topics" "$progress" "len(d['topics']) == 2 and all(0 <= t['mastery'] <= 1 for t in d['topics'])"

echo
echo "== GET /students/{id}/next-activity"
activity=$(curl -sf "${BASE}/students/${STUDENT}/next-activity")
echo "$activity" | python3 -m json.tool
check "an activity with a reason" "$activity" "d['activity']['type'] in {'explain','practice','review'} and d['reason']"

echo
echo "== POST /quiz/submit  (unknown question)"
error_body=$(curl -s -X POST "${BASE}/quiz/submit" -H 'Content-Type: application/json' \
  -d "{\"student_id\": \"${STUDENT}\", \"question_id\": \"q_missing\", \"answer\": \"x\"}")
echo "$error_body"
check "unknown question uses the error shape" "$error_body" "d['error']['code'] == 'QUESTION_NOT_FOUND'"

echo
echo "== POST /quiz/generate  (invalid body)"
bad_body=$(curl -s -X POST "${BASE}/quiz/generate" -H 'Content-Type: application/json' \
  -d "{\"student_id\": \"${STUDENT}\", \"topic\": \"cooking\"}")
echo "$bad_body"
check "invalid input uses the error shape" "$bad_body" "d['error']['code'] == 'INVALID_INPUT'"

echo
echo "== GET /_ready"
ready=$(curl -sf "http://127.0.0.1:${PORT}/_ready")
echo "$ready" | python3 -m json.tool
check "readiness lists the live components" "$ready" "d['status'] == 'ok' and d['store'] and d['grader']"

echo
echo "== ${pass} passed, ${fail} failed  (student ${STUDENT})"
[ "$fail" -eq 0 ]

# Backend and LangGraph orchestration (contracts v1.4)

Owner: Mohamed Samir (backend, API, LangGraph orchestration, project lead).
The database schema is at v1.2 and has not changed since; see `docs/database.md`.
Everything here follows `contracts/models.py` and `docs/api-contracts.md`. No new
request or response shape was invented: the FastAPI layer returns the contract
models themselves.

## What runs today

| Piece | State | Notes |
|---|---|---|
| `POST /api/v1/ask` | real | Retrieval + answer composition, logged to `ask_log` |
| `POST /api/v1/quiz/generate` | real | Contract-valid questions, stored in `questions` |
| `POST /api/v1/quiz/submit` | real | Rubric grading, `attempts` + `attempt_misconceptions`, mastery update |
| Quiz, grading and mastery for a course added to the library | real (generic) | Questions built from the retrieved course material, scored by keyword coverage; labelled `course_retrieval` / `course_retrieval_overlap` |
| `GET /api/v1/students/{id}/progress` | real | Reads `topic_mastery` and misconception counts |
| `GET /api/v1/students/{id}/next-activity` | real | Planner policy below |
| `POST /api/v1/visualize` | real with a model | Course-grounded flowchart from retrieved passages; returns `UPSTREAM_ERROR` when no LLM is configured |
| `GET /api/v1/health` | real | `{"status": "ok"}` |
| LangGraph supervisor + 4 agent nodes | real | Routing, validation edge, retry loop, SQLite checkpointer |
| Postgres store | real | Written against `db/schema.sql`, tested against PostgreSQL 16 |
| Retrieval (RAG) | **stand-in** | Keyword search over `backend/app/rag/fixtures.py`, labelled `demo_fixture/...` |
| Explainer wording | **stand-in** | Quoting the retrieved passages; a model can be switched on with `LLM_PROVIDER` |
| Question Generator | **stand-in** by default | 12 local templates per topic. `quiz_service/` (LLM, RAG-grounded) replaces it when `QUESTION_GENERATOR_BASE_URL` is set, as in `docker-compose.full.yml` |
| Grader | **stand-in** by default | Deterministic rubric/keyword grader. `quiz_service/` replaces it when `GRADER_BASE_URL` is set, as in `docker-compose.full.yml` |
| Auth / login | not in scope | `student_id` is a plain string, as the contract says |

The stand-ins sit behind adapter interfaces, so swapping one is an
environment variable, not a code change. The default `docker-compose.yml` runs every one of them;
`docker-compose.full.yml` points the RAG, question generator and grader adapters at the services.

## Courses with no template bank (v1.2)

`/ask` has accepted a course ID since v1.1; v1.2 brings quizzes, grading and mastery with it, so a
course added through the Course Library is no longer a dead end after the chat answer.

- **Questions.** `backend/app/agents/course_questions.py` retrieves chunks for the course and builds
  two kinds of question from the passages it gets: a fill-in-the-blank on a term the passage repeats,
  and "explain X as this course presents it". The reference answer is the retrieved passage, the rubric
  criteria are that passage's own key terms, and `source_refs` names the document and page. Every
  question carries `origin: "course_retrieval"`. When the course has no indexed material the request
  fails with `UPSTREAM_ERROR`; nothing is invented.
- **Grading.** `LocalGrader` scores those questions by keyword coverage of the stored passage and
  returns `graded_by: "course_retrieval_overlap"`, with feedback that says in words that it is the
  generic grader and cannot judge reasoning.
- **Routing.** `TopicRoutingGenerator` sends the three taught topics to the template bank or to
  Noureen's service, and everything else to the retrieval path. `RoutingGrader` sends generic questions
  to the local overlap grader and everything else to the configured grader, so a course with no rubric
  never reaches a rubric grader that has nothing to score it against.

How good is it? Weaker than the real generator and grader, and labelled so nobody has to guess. It
cannot ask for an algorithm trace, its questions are only as good as the retrieval behind them, and
its score is keyword coverage rather than judgement. It is the difference between "no quizzes for a new
course" and "a labelled fallback that works".

### What was actually run

PostgreSQL 16.2, the real RAG service, a lecture uploaded to a course that did not exist before, and
the real API:

```bash
# 1. RAG service, then upload one lecture to a new course
python -m uvicorn rag_service.api:app --port 8001
curl -H "X-Animus-Local: 1" -F topic=ml_foundations \
     -F "files=@ml_foundations_lecture.pdf;type=application/pdf" \
     http://127.0.0.1:8001/courses/upload          # {"indexed": true, "chunks": 3}

# 2. API on Postgres, pointed at that service
DATABASE_URL=postgresql://tutor@127.0.0.1:5432/tutor RAG_BASE_URL=http://127.0.0.1:8001 \
  python -m uvicorn app.main:app --port 8000 --app-dir backend
```

Observed on that run:

| Step | Result |
|---|---|
| `POST /quiz/generate` topic `ml_foundations`, count 4 | 4 questions, all `origin: course_retrieval`, types `short_answer` and `explain`, `source_refs` on pages 1 to 3 of the uploaded lecture |
| `POST /quiz/submit` weak answer ("not sure") | 0/10, `is_correct: false`, `graded_by: course_retrieval_overlap`, tag `other`, mastery 0.5 to 0.35 |
| `POST /quiz/submit` strong answer (the passage's own wording) | 10/10, `is_correct: true`, `graded_by: course_retrieval_overlap`, mastery 0.35 to 0.545 |
| `GET /students/s_quiz/progress` | `ml_foundations` mastery 0.545 with 2 attempts |
| `GET /students/s_quiz/next-activity` | `practice` on `ml_foundations`, difficulty `medium` |
| `POST /quiz/generate` topic `sorting` | 2 questions, `origin: template_bank`, graded `local_rubric` |
| `questions` / `attempts` / `topic_mastery` in Postgres | 4 + 2 question rows with `schema_version` 1.2, 3 attempt rows, mastery rows for both topics |

Schema parity: a database created from `db/schema.sql` and a database migrated with
`db/migrations/002_dynamic_ask_topics.sql` and `db/migrations/003_quiz_course_topics.sql` end up with
the same 36 columns, 21 constraints and 8 indexes.

## Run it

```bash
# no database, no model, no network
pip install -r backend/requirements.txt
bash backend/run_local.sh                     # http://127.0.0.1:8000/docs

# with Postgres (schema applied at startup, safe to re-run)
export DATABASE_URL=postgresql://tutor:tutor@localhost:5432/tutor
bash backend/run_local.sh

# everything, including the database
docker compose up --build
```

Tests:

```bash
python -m pytest tests backend/tests                     # contracts + backend
TEST_DATABASE_URL=postgresql://tutor:tutor@localhost:5432/tutor \
  python -m pytest backend/tests/test_postgres_store.py  # Postgres store
```

## Endpoints

Base path `/api/v1`, JSON only, `snake_case`. Every response carries an
`X-Trace-Id` header; the contract models that have a `trace_id` field carry the
same value. An incoming `X-Trace-Id` header is reused, which lets the UI and the
monitoring work follow one request across services.

| Method | Path | Request | Response |
|---|---|---|---|
| POST | `/ask` | `AskRequest` | `AskResponse` |
| POST | `/quiz/generate` | `QuizGenerateRequest` | `QuizGenerateResponse` |
| POST | `/quiz/submit` | `QuizSubmitRequest` | `GraderOutput` |
| GET | `/students/{student_id}/progress` | - | `ProgressResponse` |
| GET | `/students/{student_id}/next-activity` | - | `NextActivityResponse` |
| GET | `/health` | - | `HealthResponse` |

Errors always use one shape:

```json
{"error": {"code": "QUESTION_NOT_FOUND", "message": "question q_x does not exist"}}
```

| Code | HTTP | When |
|---|---|---|
| `INVALID_INPUT` | 422 | body does not match the contract |
| `QUESTION_NOT_FOUND` | 404 | `/quiz/submit` with an unknown `question_id` |
| `UPSTREAM_ERROR` | 502 | the RAG, generator or grader service failed, or broke the contract |
| `INTERNAL_ERROR` | 500 | anything unexpected |

The student UI is a browser app on another origin, so the API answers CORS
preflights and exposes `X-Trace-Id` to the page. Allowed origins come from
`CORS_ALLOW_ORIGINS` (comma-separated); the defaults cover the Vite dev server
on port 5173 and the API's own port. A new frontend host needs its origin added
there, or its requests fail in the browser before they reach the API.

`GET /_ready` is an internal readiness probe for Compose (database reachable,
which components are live). It is not part of the contract and is hidden from
the docs page.

## The graph

```mermaid
flowchart LR
    START --> S[supervisor]
    S -->|ask| E[explainer]
    S -->|quiz_generate| Q[question_generator]
    S -->|quiz_submit| G[grader]
    S -->|progress / next_activity| P[planner]
    G -->|valid| P
    G -->|breaks the contract| R[grader_repair]
    R -->|valid| P
    R -->|still invalid| F[finalize]
    E --> F
    Q --> F
    P --> F
    F --> END
```

- One graph serves every endpoint. `intent` selects the branch, so the routing,
  checkpointing and error handling are shared instead of duplicated per route.
- The supervisor is deterministic: it routes and writes nothing.
- `grader_repair` is the single retry `docs/api-contracts.md` asks for
  ("the orchestrator validates Grader output and retries on failure"). After two
  invalid outputs the run ends with `UPSTREAM_ERROR` and nothing is written to
  the database.
- The checkpointer (`SqliteSaver` by default) keys a thread on
  `student:<student_id>`, so `/ask` is multi-turn: the Explainer sees the earlier
  turns of the same student. Set `CHECKPOINT_BACKEND=memory` for tests.

## Adapter contracts

These are the seams the other work packages plug into. Each one is a URL in the
environment; when it is empty the local stand-in runs.

### Hana: retrieval (RAG)

`RAG_BASE_URL` -> `POST {RAG_BASE_URL}/retrieve`

```json
{"query": "how does bubble sort work?", "topic": "sorting", "k": 4}
```

```json
{"chunks": [{"doc": "lecture3.pdf", "page": 7, "text": "...", "score": 0.82}]}
```

`topic` may be `null` when the student did not name one. `results` with
`source`/`content` keys are also accepted. Those chunks become the `sources` of
`AskResponse` and are stored in `ask_log.sources`, so `doc` and `page` must be
the real course document and page the UI can show.

### Noureen: question generator

`QUESTION_GENERATOR_BASE_URL` -> `POST {QUESTION_GENERATOR_BASE_URL}/generate`

```json
{"student_id": "s_001", "topic": "sorting", "difficulty": "medium", "count": 3}
```

```json
{"questions": [{"question_id": "q_...", "topic": "sorting", "subtopic": "bubble_sort",
                "difficulty": "medium", "type": "short_answer", "prompt": "...",
                "options": null, "reference_answer": "...",
                "rubric": {"max_score": 10, "criteria": [{"id": "c1", "description": "...", "points": 6}]},
                "misconception_hints": ["wrong_pass_count"], "source_refs": [{"doc": "lecture3.pdf", "page": 7}]}]}
```

Every question is validated against `contracts.models.Question` before it is
stored. One invalid question fails the whole call with `UPSTREAM_ERROR`: better
a visible failure than a bad question in the database.

### Noureen: grader

`GRADER_BASE_URL` -> `POST {GRADER_BASE_URL}/grade`

```json
{"student_id": "s_001", "trace_id": "t_ab12cd34ef56", "answer": "the student's answer",
 "question": {"...": "the full stored Question document"}}
```

The response must be a valid `GraderOutput`. The orchestrator validates it and
retries once; a second invalid response returns `UPSTREAM_ERROR`.

### Mohamed Atef: profile database

`DATABASE_URL` is the only input. The backend applies `db/schema.sql` at startup
(idempotent) and writes exactly what `docs/database.md` says:

| API call | Writes |
|---|---|
| `/ask` | `ask_log` |
| `/quiz/generate` | `questions` |
| `/quiz/submit` | `attempts`, `attempt_misconceptions`, `topic_mastery` |
| `/progress` | reads `topic_mastery`, `attempt_misconceptions` |
| `/next-activity` | reads `topic_mastery`, `attempts` |

## Mastery and the next-activity policy

Mastery is `contracts/mastery.py`, unchanged: `new = old + 0.3 * (score/max - old)`,
starting at 0.5, so one attempt cannot jump to 0 or 1.

`/progress` lists only topics that have at least one attempt, because that is
what `topic_mastery` holds; a topic the student never touched has no row, and
showing it as 0.5 would claim knowledge nobody measured.

`/next-activity` picks the topic with the lowest mastery among attempted topics
(the first topic, `sorting`, when there are no attempts yet) and then:

| Mastery | Activity |
|---|---|
| no attempts | `explain`, easy |
| < 0.5 | `practice`, easy |
| 0.5 - 0.75 | `practice`, medium |
| 0.75 - 0.9 | `practice`, hard |
| >= 0.9 | `review`, hard |

The reason string always carries the mastery value, and the most frequent
misconception tag on that topic when there is one.

## Configuration

| Variable | Default | Meaning |
|---|---|---|
| `DATABASE_URL` | empty | Postgres DSN; empty means the in-memory store |
| `STORE_BACKEND` | `auto` | `auto`, `memory` or `postgres` |
| `APPLY_SCHEMA` | `true` | run `db/schema.sql` at startup |
| `CHECKPOINT_BACKEND` | `sqlite` | `sqlite` or `memory` |
| `CHECKPOINT_PATH` | `data/checkpoints.sqlite` | graph checkpoint file |
| `LLM_PROVIDER` | `template` | `template`, `ollama` or `openai` |
| `LLM_BASE_URL` | `http://localhost:11434` | model server |
| `LLM_MODEL` | `qwen2.5:3b` | model name |
| `LLM_API_KEY` | empty | for OpenAI-compatible servers |
| `RAG_BASE_URL` | empty | Hana's retrieval service |
| `QUESTION_GENERATOR_BASE_URL` | empty | Noureen's generator |
| `GRADER_BASE_URL` | empty | Noureen's grader |
| `GRADER_ATTEMPTS` | `2` | total grading attempts before giving up |
| `RETRIEVAL_K` | `4` | passages per `/ask` |
| `HISTORY_TURNS` | `6` | earlier turns the Explainer sees |
| `CORS_ALLOW_ORIGINS` | `http://localhost:5173`, `http://127.0.0.1:5173`, `http://localhost:8000`, `http://127.0.0.1:8000` | comma-separated browser origins allowed to call the API |

## What is not done yet

1. The three adapters are written to the shapes above but no teammate service
   existed to call, so those paths have unit tests and no live call. The first
   integration is a `docker compose` service plus one environment variable.
2. The local grader is keyword overlap against the reference answer. It rewards
   the rubric's own terms and the expected numbers and arrays, and it will
   under-score a correct paraphrase. That is Noureen's whole work package; this
   one exists so the pipeline is demonstrable.
3. The Postgres store uses one connection behind a lock. Fine for a demo and for
   Compose; a connection pool belongs to the MLOps work.
4. No auth. The contract says `student_id` is a plain string with no login.
5. The SQLite checkpointer and the single Postgres connection are safe for the
   demo and for Compose, but neither is tuned for many concurrent students.
   Under load, `CHECKPOINT_BACKEND=memory` plus a pooled Postgres store, or a
   Postgres checkpointer, is the next step. That is MLOps work, not API work.

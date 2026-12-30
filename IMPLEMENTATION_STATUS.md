# Animus CS - Implementation Status

## Completed Work

### Hana - Dataset, RAG, Vision and Evaluation

- Multi-course PDF and PowerPoint ingestion.
- Dynamic course uploads and automatic indexing.
- Source document and page tracking.
- TF-IDF, Ollama dense and hybrid retrieval.
- Persistent embedding caching.
- Multimodal retrieval and Gemma 3 vision analysis.
- QLoRA fine-tuning experiments V1 and V2.
- Base versus fine-tuned model evaluation.
- Gemma 3 4B integration with the tutor.
- Citation validation and insufficient-evidence handling.
- RAG versus no-RAG evaluation.
- AI-generated interactive course-grounded flowcharts.

### Reem - Frontend and Visual Learning

- Student dashboard and AI Tutor.
- Course Library and dynamic course selection.
- Quiz and progress interfaces.
- Interactive algorithm visualizations.
- Rotatable 3D surface visualization.

### Backend and Integration

- FastAPI and LangGraph integration.
- Shared API contracts and dynamic course support.
- PostgreSQL schema and migration updates.
- Generic course-based quiz generation and grading.
- CI coverage for backend, RAG and frontend.

## Preliminary Retrieval Evaluation

| Metric | TF-IDF | Dense | Hybrid |
|---|---:|---:|---:|
| Hit@1 | 81.25% | 81.25% | 87.50% |
| Hit@3 | 93.75% | 93.75% | 87.50% |
| Recall@5 | 82.29% | 83.85% | 78.65% |
| MRR@5 | 85.42% | 87.50% | 87.50% |

Pilot benchmark: 16 questions.

## Grounded LLM Evaluation

| Metric | Without RAG | With RAG |
|---|---:|---:|
| Overall rubric score | 66.67% | 75.00% |
| Course-specific score | 25.00% | 75.00% |

Pilot benchmark: 6 questions with AI-assisted scoring.
Valid citation labels: 15/15.
Fully supported responses: 3/6.

## Fine-Tuning Experiments

| Experiment | Base Score | Fine-tuned Score |
|---|---:|---:|
| QLoRA V1 (512 tokens) | 38.33% | 40.00% |
| QLoRA V2 | 51.67% | 32.50% |

V1 and V2 used different test benchmarks.
These experiments do not establish reliable model superiority.
The adapters are retained for research, not production deployment.

## Verification

One set of numbers for the merged code.

| Check | Where it ran | Result |
|---|---|---|
| `python -m pytest tests backend/tests` (contracts, backend, quiz service, visualization) | local run on the merged code | 98 passed, 2 skipped |
| Database schema tests (the 2 skipped above need a database URL) | local run against PostgreSQL 16 | pass |
| RAG generalization script | local | PASS |
| Course upload script | local | PASS |
| Frontend production build (`npm ci` then `npm run build`) | local | PASS |
| Frontend algorithm tests (`node --test frontend/tests/*.test.js`) | local and GitHub Actions | 3/3 PASS |
| Docker API image build | GitHub Actions | PASS |
| Five-service stack from `docker-compose.full.yml` | author's local Windows machine, Ollama on the host | 5/5 healthy, quiz generation and grading PASS |
| Monitoring snapshot (`deploy/monitor.ps1`) | author's local Windows machine | 3/3 HTTP checks |
| Experiment record collection (`deploy/track_experiments.py`) | local | 7 records |

The 2 skipped tests are the database tests. They skip unless `DATABASE_URL` or `TEST_DATABASE_URL` is
set, because `backend/tests/conftest.py` clears it for the session; run them with
`DATABASE_URL=... python -m pytest tests/test_schema.py`.

## Known Limitations

- GitHub Actions has not finished a run for the current head. The runs for the last six commits are
  still queued behind a platform incident, so CI has confirmed the code up to `1280257` and not the
  visualization or deployment work after it.
- CI builds only the API image. `Dockerfile.rag`, `Dockerfile.quiz`, `Dockerfile.frontend` and
  `docker-compose.full.yml` are not built or started by CI.
- The full stack is a local Windows and Docker Desktop setup. Ollama runs on the host, `LLM_BASE_URL`
  uses `host.docker.internal` without an `extra_hosts` entry, and `ANIMUS_DATA_DIR` must be set before
  Compose will start. It is not a one-command start on Linux.
- The quiz service and the visualization endpoint need a reachable LLM. With Ollama stopped the quiz
  service still reports healthy, `/quiz/generate` returns `UPSTREAM_ERROR` (HTTP 502) and
  `/visualize` returns "Visual generation failed".
- `/visualize` cannot work in the default `docker-compose.yml` stack: with `LLM_PROVIDER=template` it
  returns "Visual generation requires an LLM".
- The default stack runs every stand-in: local template question bank, local rubric grader, demo
  fixture corpus and the template explainer.
- No production authentication or authorization, local development database credentials, snapshot
  monitoring rather than continuous alerting, no MLflow or monitoring dashboard.
- Private lecture files, model weights and raw local artifacts are excluded from the repository.

## Remaining Work

### Hana

- Expand independent multi-course evaluation.
- Improve mathematical extraction and evidence accuracy.
- Validate generated visual descriptions.

### Reem

- Final interface and usability testing.
- Expand visual diagram types when needed.

### Mohamed Samir

- Review the visualization API contract (v1.3 and v1.4).
- Verify the final end-to-end service integration once CI runs on the current head.

### Noureen

- Own the question generator and grader package. The working implementation is in `quiz_service/`
  and was written by Hana; Noureen has no commit on it.
- Evaluate question quality and grading accuracy.

### Mohamed Atef

- Verify the deployment on a clean machine and bring `docker-compose.full.yml` into CI.
- Review the database schema and migrations, which have not changed since v1.2.
- Extend monitoring from a local snapshot to something continuous.

### Team

- Final integrated testing.
- Final report, presentation and demonstration.

The local integrated prototype is intended for demonstration and academic evaluation.
Production security, hosting, performance work and independent evaluation remain future work.

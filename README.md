# Educational-Tutor-Agent
Animus CS is an AI study companion for computer science students. Trained on tutoring examples and grounded in trusted course material, it explains concepts, asks practice questions, gives feedback and suggests what to study next. Future work will bring concepts to life with interactive visualizations of algorithms, step by step.

## Repository layout

| Path | Owner | What it is |
|---|---|---|
| `contracts/` | team | Shared Pydantic models, JSON schemas and examples. Source of truth for every API shape. |
| `db/schema.sql` | Mohamed Atef | PostgreSQL schema for the student profile. |
| `docs/api-contracts.md` | team | The contract explained: endpoints, rules, misconception tags. |
| `docs/backend.md` | Mohamed Samir | The FastAPI + LangGraph backend, its adapter contracts and configuration. |
| `backend/` | Mohamed Samir | API, LangGraph orchestration, agents, stores, tests. |

## Backend quick start

```bash
pip install -r backend/requirements.txt
bash backend/run_local.sh          # http://127.0.0.1:8000/docs
docker compose up --build          # API + Postgres
python -m pytest tests backend/tests
bash backend/scripts/smoke_test.sh # full student journey against a live server
```

No database, model server or network is needed for the local run: the backend
falls back to an in-memory store, a demo fixture corpus and a deterministic
grader, and every fallback is labelled in `docs/backend.md`.

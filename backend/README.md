# Backend

FastAPI + LangGraph implementation of the Animus CS tutor API, built against
`contracts/models.py` and `docs/api-contracts.md`.

Full documentation, the adapter contracts for the RAG pipeline, the question
generator and the grader, the mastery policy and the configuration table:
[`docs/backend.md`](../docs/backend.md).

```bash
pip install -r backend/requirements.txt
bash backend/run_local.sh        # http://127.0.0.1:8000/docs
python -m pytest tests backend/tests
```

Layout:

```text
backend/app/main.py              FastAPI app: the six contract endpoints
backend/app/runtime.py           builds store, retriever, model, agents and graph once
backend/app/graph/               state, routing, nodes, graph construction
backend/app/agents/              explainer, question generator, grader, planner
backend/app/rag/                 retrieval adapter + the demo fixture corpus
backend/app/store/               in-memory and Postgres stores
backend/tests/                   API, agent, graph and Postgres tests
backend/scripts/smoke_test.sh    runs the whole student journey against a live server
```

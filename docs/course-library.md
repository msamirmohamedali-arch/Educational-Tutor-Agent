# Course Library: local integration preview
This update adds a local Course Library and an Add New Course button to Animus.
It does not recreate the project. Apply it to the existing integration preview
checkout, review the changed files, and coordinate contract changes before merging
into main.

## Run
Stop the running RAG, backend and Vite processes. From the existing project:
```powershell
python -m pip install -r rag_service/requirements.txt
python -m rag_service.test_course_upload
python -m uvicorn rag_service.api:app --host 127.0.0.1 --port 8001
```

In the backend terminal, preserve your existing Ollama settings and run:
```powershell
$env:RAG_BASE_URL="http://127.0.0.1:8001"
$env:CORS_ALLOW_ORIGINS="http://localhost:5173,http://127.0.0.1:5173,http://localhost:5174,http://127.0.0.1:5174"
$env:CHECKPOINT_BACKEND="memory"
$env:STORE_BACKEND="memory"
python -m uvicorn backend.app.main:app --port 8000
```
Optional LLM_PROVIDER=ollama, LLM_MODEL=gemma3:4b, LLM_TIMEOUT=180.
In the frontend terminal (`cd frontend`):
```powershell
npm run dev
```
The UI defaults to RAG localhost:8001. Optionally set VITE_RAG_BASE_URL in the
frontend's local .env. The tutor still calls Samir's backend via VITE_API_BASE_URL.

## Add material
Click Add New Course or Course Library. Enter a name (English letters/digits
for the ID), choose one or more approved PDFs/PPTX files, click Upload & index
lectures. Add Lectures mode appends to an existing course. The new index is
available without restarting the RAG server. Duplicates from previous uploads
are skipped. Use Study to select the course in the AI Tutor, or search source
passages directly in the library.

The service supports 8 files per upload, 30 MiB per file, 90 MiB total, and up
to 300 pages/slides per file. No upload is silently indexed if text extraction
fails or a file is image-only. Text extraction is not full OCR, and uploaded
figures still need the reviewed vision-caption workflow. Upload/API data stay
local by default. Do not expose the RAG service publicly; local-only upload is
not a substitute for production authentication or course-access authorization.

## Extending Samir's topic contract
The preview broadens only AskRequest.topic from the three original literals
to a validated course ID. It preserves AskResponse, the existing /ask endpoint,
the LangGraph explainer, the RAG response shape, and quiz/grading/mastery
contracts. The AI Tutor can use uploaded courses automatically. Quizzes still
use the three original topics; extending the generator and grader and progress
requires the team to agree on a more general question contract, tags, planner
and persistence strategy. The current local in-memory store can log arbitrary
chat topics. A proposed PostgreSQL migration is supplied in
db/migrations/002_dynamic_ask_topics.sql; do not run it on a shared database
without review. Existing schema.sql still restricts ask_log.topic until the
migration is applied. This change is only a local preview; do not claim
the project's full general-course workflow or PostgreSQL migration is tested.

## Verification
Backend unit tests validate upload, new/existing course, immediate retrieval,
duplicate handling, bad file, missing/unauthorized origin, and persistence
across restart. AskRequest validates a novel topic while the quiz contract
still rejects unsupported topics. Full browser/frontend build and integrated
model/DB testing must be done on the user's machine.

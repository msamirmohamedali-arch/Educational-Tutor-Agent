# Animus — Hana & Reem: multi-course RAG and visuals
## Scope
All nine supplied Optimization lectures (239 PDF pages) are included privately,
as the first real course. No new production corpus uses invented course notes.
The older `hana/` folder is a legacy synthetic pilot only: use `rag_service/`
for the real integration. No LoRA training or new weights are claimed.
The shared contract is version 1.1: `AskRequest.topic` was widened from the three fixed topics to a
validated course ID so `/ask` can answer on an uploaded course. Nothing else in the contract changed.
The team's backend remains responsible for explanations, generation and grading.

## Start Hana's API on Windows / VS Code
Open the extracted `project` folder, then PowerShell:
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
$env:HF_HOME = "D:\HuggingFaceCache"
$env:PIP_CACHE_DIR = "D:\pip-cache"
python -m pip install -r rag_service/requirements.txt
python -m rag_service.corpus
python -m rag_service.evaluate
python -m rag_service.evaluate_visual
python -m rag_service.test_generalization
python -m uvicorn rag_service.api:app --host 127.0.0.1 --port 8001
```
Open http://127.0.0.1:8001/docs and try POST /retrieve:
```json
{"query":"Explain Newton's method","topic":"optimization","k":3}
```
The returned JSON is exactly `{"chunks":[{"doc":"relative source path","page":1,"text":"source text","score":0.0}]}`
where the shown values are illustrative, not actual retrieval results.
The page is one-based; score is similarity, not a probability. Missing topics
return HTTP 503; invalid inputs HTTP 422. No fake fallback.

## Add a course
Create `rag_service/materials/<topic-id>/` (lowercase letters, numbers, underscores
or hyphens) and put approved PDFs or PPTX there. Indexing discovers folders
automatically. Run ingestion and restart the API. Example: `data_structures`.
The general Optimization collection includes all lectures; an optional alias
in topic_aliases.json maps the existing shared backend's gradient_descent topic
to lectures 2–6, without copying source files. Sorting and graph traversal have
no real lectures yet. `/ask` accepts any course ID since contract v1.1; quizzes, grading and mastery
still cover only the three taught topics, so a new course can be discussed but
not yet quizzed until the generator, grader and database are widened.

## Visual understanding
PDF text is extracted page by page. Reviewed visual descriptions are indexed
as separate source-linked chunks with document, page and file fingerprint.
Only selected pages have reviewed descriptions; this is not full visual OCR
or a trained multimodal model. For additional PDFs use local Ollama:
```powershell
ollama list
python -m rag_service.vision generate --topic optimization --page 10 --limit 1
```
Requires a running Ollama vision model (default gemma3:4b, configurable by
--model). Review outputs/vision_drafts.jsonl and the source page, then use:
```powershell
python -m rag_service.vision accept --doc "optimization/EXACT_FILENAME.pdf" --page 10
```
Replace the filename with the actual one in the draft. Generate can use
--limit 0 for all matching PDF pages, which may take significant time.
Restart the API to include approved notes. PPTX text ingestion works, but
automatic visual captioning currently supports PDFs only. The local model
was not run here; 4GB VRAM may require CPU offloading. Do not treat its
descriptions as verified until reviewed.

## Reem UI
In a separate terminal:
```powershell
cd frontend
Copy-Item .env.example .env
npm ci
npm run dev
```
Set VITE_API_BASE_URL to Samir's actual backend base URL (not port 8001
retrieval API). Default http://localhost:8000/api/v1 is an assumption.
The frontend uses real responses/errors, supports free-text answers when
options are empty, and shows interactive gradient descent, bubble sort and
BFS/DFS examples. These are teaching simulations, not quiz measurements.
Gradient descent includes a rotatable projected 3D surface.
To enable additional topics after the backend supports them set
VITE_TOPICS=sorting,graph_traversal,gradient_descent,optimization
(or other approved topic IDs) then restart Vite.

Optional future explainer response extension, backwards compatible if Samir
agrees: `visualization: {type:"surface",title:"...",z:[[0,1],[1,2]]}`.
The UI can render a validated 2–50 by 2–50 finite numeric surface grid as
a rotatable 3D projection. It never executes model-generated code. The
backend must generate the correct grid tied to the actual explanation;
arbitrary-topic visuals are not automatically produced by retrieval.
Unsupported visual types are ignored. Original /retrieve schema is unchanged.

## Handoff
Hana sends Samir the private reachable retrieval URL. Same PC:
http://127.0.0.1:8001/retrieve. Different PC/container: localhost will not
work; use the agreed private deployment or Docker service DNS and port.
No public service was deployed. Keep the lecture archive, extracted text,
captions and results out of public repositories. They are ignored by Git.

## Tests and limitations
TF-IDF tested locally; see outputs/evaluation_tfidf.json and
visual_retrieval_comparison.json. Small assistant-authored exploratory tests
are not independent accuracy claims. Generalization tested with isolated
temporary fixtures only, not production data. Pure JS simulation tests:
`cd frontend; node --test tests/visualAlgorithms.test.js`.
Full frontend install/build and integration with actual main backend not run.
Dense optional: install requirements-dense.txt and set RAG_METHOD=dense;
model download and FAISS setup remain unverified.

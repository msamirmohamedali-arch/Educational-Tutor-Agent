# Full Local Docker Deployment

## Architecture

- Frontend: React and Nginx.
- Backend: FastAPI and LangGraph.
- Retrieval: RAG service using TF-IDF.
- Quiz: LLM question generator and rubric grader.
- Database: PostgreSQL 16.
- Checkpointing: SQLite with a persistent volume.
- LLM: Gemma 3 4B through host Ollama.

The five Docker services communicate over an internal network.
The frontend is exposed locally at http://localhost:5180.

Ollama runs on the host, outside Docker.

## Setup

Docker Desktop and Ollama must be running.
The Gemma 3 4B model must be available locally.

Prepare an external data directory containing:

- materials/
- topic_aliases.json, when needed
- visual_notes.jsonl, when available

Set the data directory in PowerShell:

$env:ANIMUS_DATA_DIR = "D:/Downloads/Animus-Docker-Data"

Build the services:

docker compose -f docker-compose.full.yml build

Start the services:

docker compose -f docker-compose.full.yml up -d --no-build

Check service status:

docker compose -f docker-compose.full.yml ps -a

Open http://localhost:5180.

## Persistent Storage

PostgreSQL uses the pgdata named volume.
SQLite checkpoints use the apidata named volume.
Course materials use an external host directory.

Student progress was retrieved after restarting the backend.
Additional quiz attempts occurred during the test.

Do not use docker compose down -v unless intentional
deletion of database and checkpoint volumes is required.

## Troubleshooting

The initial PostgreSQL initialization encountered a
temporary-server shutdown timeout. Starting the database
again resolved the observed failure.

Ollama also encountered GPU discovery warnings and
generated repeated special tokens.

The same model generated a correct answer on CPU.
Disabling Vulkan resolved the observed generation failure
in the subsequent Docker chat and quiz tests.

On the affected Windows machine, quit the existing Ollama
server and start it in a separate PowerShell terminal:

$env:OLLAMA_VULKAN = "0"
ollama serve

This is a machine-specific workaround, not a universal
requirement.

## Monitoring

Run:

.\deploy\monitor.ps1

The script records container health, CPU and RAM usage,
HTTP response times, and the current Git commit.

Observed verification:

- Healthy containers: 5/5.
- Successful HTTP checks: 3/3.
- Container memory usage: approximately 375 MiB.

The memory measurement excludes host Ollama and Windows.

## Experiment Tracking

Run:

python deploy/track_experiments.py

Seven historical experiment records were collected.
The script records result locations, SHA-256 hashes,
collection date and Git commit.

Collection does not reproduce the original experiments.
Original training commits are recorded only when provided.

Generated reports are kept locally under deploy/reports/.

## Verification

- Backend and contract tests: 87 passed, 2 skipped.
- RAG generalization: PASS.
- Course upload automated test: PASS.
- Docker image builds: PASS.
- PostgreSQL connection and schema initialization: PASS.
- Quiz generation and grading in Docker: PASS.
- Student progress retrieval after backend restart: PASS.
- Dynamic flowchart generation in Docker: PASS.
- Manual course upload in Docker: PASS.
- Monitoring snapshot: PASS.
- Historical experiment collection: PASS.

## Limitations

This is a local integrated prototype, not a production
public deployment.

- Local development database credentials.
- No production authentication or authorization.
- Snapshot monitoring rather than continuous alerting.
- The health checks do not prove the LLM is reachable: with Ollama stopped the quiz container still
  reports healthy and quiz requests fail with HTTP 502.
- `host.docker.internal` is a Docker Desktop address. On Linux Docker it needs an `extra_hosts`
  mapping, which this file does not define.
- No MLflow or dedicated monitoring dashboard.
- LLM latency depends on available CPU and GPU resources.
- Generated educational content requires verification.
- QLoRA adapters are experimental and not deployed.
- Independent evaluation remains future work.
- Full live AI Tutor verification should be recorded separately.

Private course materials, model weights, credentials and
raw local reports must not be committed.

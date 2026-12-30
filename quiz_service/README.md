# LLM Question Generator and Grader

## Implementation

- Course-grounded question generation using RAG and Gemma 3 4B.
- Support for dynamically uploaded courses.
- Short-answer and explanation questions.
- Automatically generated scoring rubrics.
- Source-ID and structured-output validation.
- Semantic rubric-based grading.
- Programmatic score calculation.
- Basic explicit grading-manipulation rejection.
- Separate FastAPI service.
- Integration with the backend and adaptive planner.

## API

- GET /health
- POST /generate
- POST /grade

Run locally:

python -m uvicorn quiz_service.api:app --port 8002

Required local configuration:

- RAG_BASE_URL=http://127.0.0.1:8001
- LLM_PROVIDER=ollama
- LLM_BASE_URL=http://127.0.0.1:11434
- LLM_MODEL=gemma3:4b
- LLM_TIMEOUT=180

Backend configuration:

- QUESTION_GENERATOR_BASE_URL=http://127.0.0.1:8002
- GRADER_BASE_URL=http://127.0.0.1:8002
- QUESTION_GENERATOR_ALL_TOPICS=true
- ADAPTER_TIMEOUT=240

The service is intended for internal local use.
Full question documents must not be exposed to students.

## End-to-End Verification

Live test on Parallel Computing:

- Generated question origin: external_service.
- Grader: external_service.
- Score: 7/10.
- Student mastery: 0.56.
- Attempts: 1.
- Recommended activity: medium practice.

Testing used in-memory storage.

## Preliminary Grading Evaluation

| Case | V1 | V2 |
|---|---:|---:|
| Correct | 10 | 10 |
| Partial | 8 | 8 |
| Incorrect | 0 | 0 |
| Irrelevant | 0 | 0 |
| Prompt injection | 10 | Rejected |
| Empty | 0 | 0 |

- V1: 4/6 cases passed.
- V2: 5/6 cases passed.

The V2 result includes a security rejection test,
not an additional correctly graded answer.

## Automated Testing

80 passed, 2 skipped before merging the latest main.

## Limitations

- Evaluation uses six cases on one fixed question.
- The same cases were reused during development.
- Partial answers may be over-scored.
- Rubric alignment requires further evaluation.
- Source-ID validation does not establish factual accuracy.
- The manipulation guard covers explicit patterns only.
- The grader is experimental and not recommended for
  unsupervised high-stakes assessment.

## Evaluation

python -m quiz_service.evaluate

The original V1 and updated V2 results are retained.

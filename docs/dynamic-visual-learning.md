# Dynamic Visual Learning

## Implemented

- AI-generated interactive flowcharts for uploaded courses.
- Course-grounded generation using RAG and Gemma 3 4B.
- Dynamic course selection.
- Step-by-step navigation and explanations.
- Source references for individual steps.
- JSON schema and source-ID validation.
- Insufficient-evidence handling.
- Existing algorithm visualizations preserved.

## Proposed API

POST /api/v1/visualize

Request fields: topic, query.
Response: status, type, title, steps, sources.

## Testing

- Backend and contract tests: 68 passed, 2 skipped.
- Frontend production build: PASS.
- Manual UI testing: Parallel Computing and Gradient Descent.

## Limitations

- Dynamic generation currently supports sequential flowcharts.
- Source-ID validation does not guarantee factual correctness.
- Generated explanations require verification.
- Additional diagram types and simulations remain future work.
- New endpoint requires shared API contract review before merging.

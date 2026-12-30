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

## Remaining Work

### Hana

- Expand independent multi-course evaluation.
- Improve mathematical extraction and evidence accuracy.
- Validate generated visual descriptions.

### Reem

- Final interface and usability testing.
- Expand visual diagram types when needed.

### Mohamed Samir

- Review the new visualization API contract.
- Verify final end-to-end service integration.

### Noureen

- Integrate the full question generator and grader for uploaded courses.
- Evaluate question quality and grading accuracy.

### Mohamed Atef

- Complete persistent storage and deployment integration.
- Integrate all services into Docker Compose.
- Complete monitoring and experiment tracking.

### Team

- Final integrated testing.
- Final report, presentation and demonstration.

## Integration Status

The integrated local prototype has been demonstrated.
Production-ready deployment and independent evaluation remain in progress.

Private lecture files, model weights and raw local artifacts
are excluded from the shared repository.

## Final Merged-Code Verification

- Backend and contract tests: 72 passed, 2 skipped.
- RAG generalization test: PASS.
- Course upload test: PASS.
- Fine-tuning V1 dataset validation: PASS.
- Frontend production build: PASS.
- Frontend algorithm tests: 3/3 passed.

These checks cover the merged code and do not replace
full production deployment or live PostgreSQL and LLM testing.

## Latest Integrated Prototype Status

This section supersedes earlier implementation-status
entries where they differ.

### Completed Integration

- Dynamic course-based frontend and grading feedback.
- Shared visualization API contracts.
- Course-grounded LLM question generation and grading.
- Full five-service Docker deployment.
- PostgreSQL and persistent SQLite checkpoint integration.
- Local resource and service-health monitoring.
- Historical experiment-result tracking.

### Latest Verification

- Backend and contract tests: 87 passed, 2 skipped.
- RAG generalization: PASS.
- Course upload: PASS.
- Docker service health: 5/5.
- Monitoring HTTP checks: 3/3.
- Experiment records collected: 7.

### Remaining Beyond the Local Prototype

- Independent and larger-scale evaluation.
- Production security and hosting.
- Performance optimization.
- Continuous monitoring and alerting.
- Further grading and visual-evidence validation.

The implemented local prototype is intended for
demonstration and academic evaluation.

## Final Prototype Verification - Contracts v1.4

This section supersedes earlier implementation status entries.

- Backend and contract tests: 98 passed, 2 skipped.
- Docker API and quiz images rebuilt successfully.
- All five Docker services healthy.
- Live RAG-grounded Gemma 3 answer generation: PASS.
- Citation validation and extractive fallback: PASS.
- Live visualization generation with API v1.4: PASS.
- Visualization response: 5 steps with 4 valid source references.
- Shared visualization contract review: completed.
- Persistent student progress previously verified.
- Core prototype implementation completed.

The system is ready for academic demonstration.
GitHub Actions confirmation remains pending.

Experimental evaluation, performance optimization and
production deployment remain future work.

# Animus CS - Implementation Status

## Completed Features

### Hana - Dataset, RAG and Vision

- Real university course material ingestion.
- PDF and PowerPoint support.
- Multi-course RAG pipeline using TF-IDF.
- Source document and page tracking.
- FastAPI retrieval endpoint.
- Local vision model integration using Gemma 3.
- Preliminary text and visual retrieval evaluation.
- Successful integration with Samir's backend.

### Reem - Frontend

- Student dashboard and AI Tutor.
- Multiple-choice and free-text answer support.
- Real API responses and error handling.
- Interactive gradient descent visualization.
- Rotatable 3D surface visualization.
- Sorting and graph traversal animations.

### Integration and New Features

- Backend, frontend and RAG integration.
- Dynamic Course Library.
- Add New Course functionality.
- Upload additional lectures to existing courses.
- Automatic text extraction and indexing.
- Duplicate upload detection.
- Dynamic course selection in AI Tutor.
- Local Ollama LLM integration.
- Successful course upload and retrieval tests.

## Preliminary Retrieval Results

| Metric | Result |
|---|---:|
| Initial University Lectures | 9 |
| Initial PDF Pages | 239 |
| Initial Total Chunks | 245 |
| Hit@1 | 81.25% |
| Hit@3 | 93.75% |
| MRR@5 | 85.42% |
| Visual Hit@3 | 80% |

These results are based on a small preliminary benchmark.

## Remaining Work

### Hana

- Dense retrieval evaluation.
- TF-IDF vs Dense Retrieval comparison.
- LoRA fine-tuning.
- Final model evaluation.
- Improve mathematical equation extraction.
- Validate automatically generated visual descriptions.

### Reem

- Dynamic visual generation for different courses.
- Extend visualization beyond predefined examples.
- Improve course-based quiz and progress interfaces.

### Mohamed Samir

- Review the dynamic course API contract. Done in contracts v1.1.
- Extend full LangGraph integration to arbitrary courses. Done in contracts v1.2 for quizzes, grading and
  mastery, through the generic course-retrieval path described in `docs/backend.md`.

### Noureen

- Integrate dynamic question generation.
- Support grading for newly uploaded courses.
- Evaluate question quality and grading performance.

### Mohamed Atef

- Review database migration for dynamic courses.
- Enable persistent student progress.
- Integrate all services into Docker Compose.
- Monitoring and experiment tracking.

## Current Limitations

- Chat supports newly added course topics.
- Quizzes, grading and mastery work for newly added courses through a labelled generic fallback: questions are built from the retrieved course material (`origin: course_retrieval`) and scored by keyword coverage (`graded_by: course_retrieval_overlap`), not by Noureen's generator and grader. The generic path cannot ask for an algorithm trace and cannot judge reasoning.
- Visual explanations currently use predefined interactive examples.
- Vision captions require factual and mathematical validation.
- Local integration currently uses an in-memory student store.
- Private university materials are excluded from GitHub.

## Integration Status

The local integrated prototype has been tested successfully.
The final production-ready integration is still in progress.


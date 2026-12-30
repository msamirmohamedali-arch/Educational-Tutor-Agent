# Animus CS: API and Data Contracts (v1.4)

Shared agreements between backend, UI, grader, model and database work. The code in `contracts/models.py` is the source of truth; this page explains it.

## Decisions
| Decision | Value |
|---|---|
| Topics for quiz, grading and mastery (v1.2) | one of the three taught topics (`sorting`, `graph_traversal`, `gradient_descent`) or any course ID matching `^[a-z0-9][a-z0-9_-]{0,79}$` |
| Topic for `/ask` (v1.1) | any course ID matching `^[a-z0-9][a-z0-9_-]{0,79}$`, so an uploaded course can be discussed before it has quizzes |
| Scoring | 0 to 10 per question (`max_score` = 10) |
| Question types | `mcq`, `short_answer`, `explain`, `trace_steps` |
| Difficulty | `easy`, `medium`, `hard` |
| Student ID | plain string (for example `s_001`), no login in the MVP |
| Mastery score | 0 to 1, computed by the Planner (Samir) from the stored attempts |
| `is_correct` | true when score is at least 70% of `max_score` |

## Conventions
- Base path `/api/v1`, JSON only, `snake_case` field names.
- API responses carry an `X-Trace-Id` header. Models with a trace_id field also expose it in the response body.
- Errors use one shape: `{"error": {"code": "INVALID_INPUT", "message": "..."}}`.
- Every stored document carries `schema_version`.

## Endpoints
| Method | Path | Request model | Response model | Main users |
|---|---|---|---|---|
| POST | `/ask` | `AskRequest` | `AskResponse` | UI, Explainer |
| POST | `/quiz/generate` | `QuizGenerateRequest` | `QuizGenerateResponse` | UI, Question Generator |
| POST | `/quiz/submit` | `QuizSubmitRequest` | `GraderOutput` | UI, Grader, profile DB |
| GET | `/students/{student_id}/progress` | none | `ProgressResponse` | UI, profile DB |
| GET | `/students/{student_id}/next-activity` | none | `NextActivityResponse` | UI, Planner |
| POST | `/visualize` | `VisualRequest` | `VisualResponse` | UI, Visual Learning |
| GET | `/health` | none | `HealthResponse` | Docker, CI |

## Rules enforced by the models
1. Rubric criteria points add up to `max_score`.
2. `mcq` questions have at least 2 options; other types have `options: null`.
3. The UI only receives `StudentQuestion`. Reference answers, rubrics and hints stay on the server.
4. Grader `score` equals the sum of `points_awarded`, and never exceeds `max_score`.
5. Misconception tags come only from the fixed list below. The orchestrator validates Grader output and retries on failure.
6. A `Question` says which generator produced it in `origin` (`template_bank`, `external_service` or `course_retrieval`), and a `GraderOutput` says which grader scored it in `graded_by` (`local_rubric`, `external_service` or `course_retrieval_overlap`). Both default to the v1.1 values, so older payloads and stored questions stay valid.

## Version history
| Version | Change |
|---|---|
| 1.4 | Stronger visualization response consistency and source validation. |
| 1.3 | Shared visualization request, response, step and source models. Existing visualization payload remains compatible. |
| 1.2 | Quiz, grading and mastery widened to a course added through the Course Library. `Question.topic`, `StudentQuestion.topic`, `QuizGenerateRequest.topic`, `TopicProgress.topic` and `Activity.topic` accept a taught topic or a course ID. `Question.origin` and `GraderOutput.graded_by` name the generator and the grader, so a generic fallback is visible in every payload. `db/schema.sql` applies the course-ID pattern to `questions.topic` and `topic_mastery.topic`; an existing database needs `db/migrations/003_quiz_course_topics.sql`. |
| 1.1 | `AskRequest.topic` widened from the three fixed topics to a validated course ID, so `/ask` works for a course a student uploaded to the library. Quiz, grading, mastery, `Question` and `GraderOutput` are unchanged. `db/schema.sql` now enforces the same pattern on `ask_log.topic`; an existing database needs `db/migrations/002_dynamic_ask_topics.sql`. |
| 1.0 | Initial contracts. |

## Course topics and the generic path (v1.2)

A course ID is the folder name of a course indexed by the RAG service, so it is also the topic a
question, an attempt and a mastery row are keyed by. The three taught topics keep their hand-written
question bank and rubrics. Any other topic uses the generic path:

- `POST /quiz/generate` builds questions from the retrieved course material. Each question carries
  `origin: "course_retrieval"` and its `source_refs` name the document and page it came from. If the
  course has no indexed material, the call fails with `UPSTREAM_ERROR` instead of inventing questions.
- `POST /quiz/submit` scores those questions by keyword coverage against the retrieved passage and
  returns `graded_by: "course_retrieval_overlap"`, with feedback that says so in words. It is weaker
  than a rubric grader: it cannot judge reasoning, wording or a partially correct argument.
- `GET /students/{id}/progress` and `/next-activity` report the course topic like any other topic.

The generic path is a fallback, not a substitute for Noureen's generator and grader. It exists so a
course added to the library is not a dead end, and every response marks it as what it is.

## Misconception tags
| Topic | Tags |
|---|---|
| Sorting | `wrong_pass_count`, `confuses_best_worst_case`, `swaps_vs_comparisons`, `confuses_merge_and_quick` |
| Graph traversal | `queue_stack_mixup`, `wrong_visit_order`, `assumes_dfs_shortest_path`, `ignores_visited_set` |
| Gradient descent | `wrong_lr_effect`, `wrong_gradient_direction`, `momentum_misunderstood`, `sgd_vs_batch_confused` |
| Any | `other` |

## Working with the contracts
```bash
pip install -r contracts/requirements.txt
python contracts/export_schemas.py   # regenerates contracts/schemas/*.json
pytest                                # validates examples and rules
```
Samples live in `contracts/examples/`. To change a contract: open a pull request, announce it in the group chat, update the examples and bump `SCHEMA_VERSION`.


## Visualization API (v1.4)

POST /api/v1/visualize

- Accepts a course topic and a non-blank query.
- Returns flowchart steps and their source references.
- Supports dynamically uploaded courses.
- Returns insufficient status when evidence is unavailable.
- Generated source IDs are validated by the visual generator.
- Existing UI response format is preserved.

Source-ID validation does not establish factual correctness.


### Visualization Contract Review

- Valid flowcharts contain 2 to 6 steps.
- Every step references an existing source.
- Duplicate and unused source IDs are rejected.
- Invalid document names and page numbers are rejected.
- Insufficient-evidence responses contain no visual content.
- Invalid generated response metadata produces an upstream error.
- Existing frontend payload structure is preserved.

Verification: 98 passed, 2 skipped.

These checks validate response structure and source consistency,
not the factual accuracy of generated explanations.

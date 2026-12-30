# Animus — reviewed pilot tutoring dataset

Place the three JSONL files inside `D:\Downloads\Animus-GitHub\fine_tuning\data`.
Keep the original draft files. No private lecture text is included in these new files.

- train_reviewed.jsonl: 66 supervised examples (48 reviewed drafts + 18 original examples)
- validation_reviewed.jsonl: 18 supervised examples (12 reviewed drafts + 6 original examples)
- test_benchmark.jsonl: 20 held-out prompts, reference answers and three rubric criteria each. NEVER include this file in training or hyperparameter selection.
- dataset_report.json: counts, review information and checks.

The original questions were retained. Answers with substantive errors or imprecise teaching were revised; for instance binary search complexity, regression coefficients, Python closure scope, hash functions, neural-network arithmetic, and memory protection. The existing reviewed fields refer to assistant content review, not independent human expert review; a human subject-matter spot-check is recommended before training.

The new practice citations (S, V and T labels) are deliberately synthetic mini-excerpts supplied within the prompts, NOT real university references. They teach grounding and abstention when evidence is missing.

Use the messages field only for SFT. Keep metadata for auditing. Use the same base model, quantization, prompts, generation settings, and rubric when comparing before/after fine-tuning. The test covers held-out assigned topic families, not every possible course. Exact question duplication and assigned-topic overlap were checked, but semantic overlap and base-model pretraining contamination cannot be excluded.

This small pilot dataset tests the workflow; it is not evidence that fine-tuning improves all tutoring tasks. The test references/rubrics are assistant-authored and are not independently validated. Report results only after actual evaluation. The benchmark tests textual tutoring, not automatic visual generation or RAG retrieval accuracy.

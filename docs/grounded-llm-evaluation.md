# Grounded LLM Evaluation

## Experimental Setup

- Model: Gemma 3 4B via Ollama
- Retrieval: TF-IDF, Top-4 chunks
- Temperature: 0
- Maximum generated tokens: 256
- Questions: 6
- Generated responses: 12
- Same model and generation settings in both conditions
- AI-assisted rubric scoring

## Results

| Metric | Without RAG | With RAG |
|---|---:|---:|
| General knowledge | 83.33% | 66.67% |
| Course-specific questions | 25% | 75% |
| Missing-information handling | 100% | 100% |
| Overall rubric score | 66.67% | 75% |
| Mean generation time | 5.51 s | 14.30 s |
| Mean generation time excluding Q1 | 5.77 s | 4.47 s |

## Citation Evaluation

- Valid citation labels: 15/15 (100%)
- Fully supported responses: 3/6 (50%)
- Partially supported responses: 3/6
- Appropriate abstention when retrieved evidence lacked the answer.

## Findings

RAG improved the course-specific rubric score by
50 percentage points and the overall score by
8.33 percentage points.

Valid citation labels do not guarantee factual correctness.
Some retrieved information was incorrectly interpreted.

## Limitations

- Small exploratory benchmark focused on gradient descent.
- AI-assisted scoring requires independent human review.
- Answer wording revealed the evaluation condition.
- Randomized answer ordering happened to be identical for all questions.
- First-request latency may include model loading.
- Generation latency excludes retrieval time.
- Direct Ollama evaluation, not a full backend performance benchmark.
- Visual descriptions require instructor verification.
- Results do not establish general superiority across all courses.

## Future Work

- Expand the multi-course benchmark.
- Improve evidence interpretation and citation verification.
- Conduct independent human evaluation.
- Evaluate end-to-end latency.
- Compare retrieval configurations on answer quality.

# QLoRA Fine-Tuning V2

## Dataset

- Training: 300 examples
- Validation: 60 examples
- Testing: 40 examples
- Topic-disjoint splits
- Synthetic and AI-assisted educational examples

## Results

| Metric | Base | Fine-tuned V2 |
|---|---:|---:|
| Validation Loss | 6.7998 | 2.4906 |
| Rubric Score | 51.67% | 32.50% |
| Token Limit Hit Rate | 100% | 5% |

## Findings

Fine-tuning reduced validation loss and substantially
reduced generation-limit hits.

However, answer quality declined on the held-out benchmark.

## Limitations

- Small synthetic and template-based dataset.
- AI-assisted scoring requires independent human review.
- V1 and V2 originally used different test benchmarks.
- Lower validation loss does not guarantee better factual accuracy.
- V2 is not recommended for production deployment at this stage.

## Next Steps

- Compare Base, V1 and V2 on a common benchmark.
- Evaluate Gemma 3 4B with grounded RAG.
- Select the best configuration for backend integration.

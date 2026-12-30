# Retrieval Evaluation

## Experimental Setup

- Corpus: 294 chunks from university course materials.
- Evaluation: 16 manually labelled pilot questions.
- Sparse retrieval: TF-IDF with unigrams and bigrams.
- Dense retrieval: Ollama nomic-embed-text (768 dimensions).
- Similarity: cosine similarity.
- Hybrid retrieval: Reciprocal Rank Fusion (RRF).
- RRF constant: 60.
- Candidate depth: 20 per retrieval method.
- Local GPU: NVIDIA RTX 3050, 4 GB VRAM.
- Persistent embedding cache.

## Results

| Metric | TF-IDF | Dense | Hybrid |
|---|---:|---:|---:|
| Hit@1 | 81.25% | 81.25% | 87.50% |
| Hit@3 | 93.75% | 93.75% | 87.50% |
| Hit@5 | 93.75% | 93.75% | 87.50% |
| Recall@1 | 67.19% | 56.77% | 66.15% |
| Recall@3 | 80.21% | 79.17% | 77.08% |
| Recall@5 | 82.29% | 83.85% | 78.65% |
| MRR@5 | 85.42% | 87.50% | 87.50% |
| API Tests | PASS | PASS | PASS |

## Findings

Hybrid retrieval achieved the highest Hit@1.
Dense retrieval achieved the highest Recall@5.
TF-IDF achieved the highest Recall@1 and Recall@3.
All three methods remain available.

## Limitations

This is a small exploratory benchmark, not an
independent final evaluation. Relevance labels
may be incomplete. Further multi-course evaluation
is required.

## Usage

Set RAG_METHOD to one of:

- tfidf
- ollama_dense
- hybrid

Run: python -m rag_service.evaluate

## Future Work

- Expand the evaluation benchmark.
- Prepare the supervised fine-tuning dataset.
- LoRA fine-tuning.
- Evaluate the base and fine-tuned models.

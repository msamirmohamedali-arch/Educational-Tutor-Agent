# LoRA Fine-Tuning Experiment

## Implemented

- Educational tutoring dataset preparation.
- Training, validation and test separation.
- Local 4-bit quantized LoRA fine-tuning.
- Base versus fine-tuned model evaluation.
- Blind rubric-based answer scoring.

## Training Configuration

- Base model: Google Gemma 3 1B IT
- GPU: NVIDIA RTX 3050 Ti Laptop (4 GB)
- Training examples: 66
- Validation examples: 18
- Test questions: 20
- Epochs: 2
- Trainable parameters: 372,736
- Trainable percentage: 0.0373%
- Training runtime: 97.85 seconds

## Results

| Metric | Base Model | Fine-tuned Model |
|---|---:|---:|
| Validation Loss | 5.6888 | 4.0898 |
| Rubric Score (192 tokens) | 28.33% | 23.33% |
| Rubric Score (512 tokens) | 38.33% | 40.00% |
| Token Limit Hits (512) | 20/20 | 19/20 |

Validation loss decreased by 28.11%.

## Conclusion

LoRA successfully adapted the model on a consumer GPU.
However, the improvement in answer quality remains limited.

## Limitations

- Small experimental dataset.
- AI-assisted rubric scoring requires independent human review.
- Many generated answers reached the token limit.
- Both generation experiments used the same test questions.
- Results do not establish significant model superiority.
- The fine-tuned model is not yet integrated into production.
- This text-only experiment is separate from Gemma 3 4B vision analysis.

## Future Work

- Expand and improve the training dataset.
- Improve answer accuracy and conciseness.
- Conduct independent held-out evaluation.
- Integrate the adapter with the backend if justified.

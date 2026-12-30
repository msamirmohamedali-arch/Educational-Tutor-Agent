# Local VS Code pilot — Gemma 3 1B QLoRA

Extract this archive at the EXISTING Animus repository root. It only adds
new files under fine_tuning/; keep build_dataset.py, the data folder, and
all existing services.

This is deliberately a **text-only 1B** local pilot, not the 4B vision model.
With a 4 GB RTX 3050, even the 1B run can run out of VRAM. The 4B Ollama
model is not changed and cannot load the 1B adapter. For 4B training use a
higher-memory GPU and the separate Colab workflow. No training or accuracy
result is claimed in this package.

## Setup in Windows PowerShell (D drive)

From the repository:

    python -m venv D:\Downloads\Animus-LoRA-Venv
    & "D:\Downloads\Animus-LoRA-Venv\Scripts\Activate.ps1"
    $env:HF_HOME = "D:\HuggingFaceCache"
    $env:PIP_CACHE_DIR = "D:\pip-cache"
    $env:TEMP = "D:\Animus-LoRA-Temp"
    $env:TMP = $env:TEMP
    New-Item -ItemType Directory -Force $env:TEMP
    python -m pip install torch==2.6.0 --index-url https://download.pytorch.org/whl/cu124
    python -m pip install -r fine_tuning/requirements.txt
    python -m pip check

Use a dedicated environment; do not change the existing RAG/backend venv.
The CUDA 12.4 PyTorch wheel is an explicit tested-era version selection for
the existing driver; Windows GPU compatibility must be checked locally.

Accept the license/access conditions at https://huggingface.co/google/gemma-3-1b-it
and create a read-only token at https://huggingface.co/settings/tokens. The
scripts request an existing cached token or prompt securely. Do not save
tokens in the repository, README, or a chat transcript.

## Run in order

    python fine_tuning/check_data.py
    python -c "import torch; print(torch.__version__, torch.cuda.is_available()); print(torch.cuda.get_device_name(0) if torch.cuda.is_available() else 'NO CUDA')"
    ollama ps

Unload active Ollama models with ollama stop MODEL_NAME (if any are listed).
Close GPU-heavy apps before training. Do not delete downloaded models.

    python fine_tuning/train.py --smoke

That command runs a real forward/backward pass on the longest supervised
example. It does NOT save an adapter or imply completed training. If CUDA OOM
occurs, stop and inspect available VRAM; no automatic truncation or switch to
CPU is done. If the tokenizer finds a row longer than 512, inspect the row
and decide whether to increase --max-length (memory cost) or revise it.

If the smoke passes:

    python fine_tuning/train.py
    python fine_tuning/evaluate.py

Training uses a fixed 2-epoch pilot, rank 4, batch size 1, gradient
accumulation 4, assistant-only loss, 4-bit NF4. Validation loss is recorded
before and after. Evaluation enables/disables the trained adapter on the
same frozen checkpoint, with the same greedy prompts and limits. The test
set is not used for optimization. Review blind_rubric.csv without opening
rubric_key.json first. Enter 0 or 1 for each criterion, then run:

    python fine_tuning/score_rubric.py

Outputs are in fine_tuning/outputs/gemma3_1b_local/. Keep local data and model
outputs ignored by Git; commit scripts and aggregate metrics only after
review. Use human review of the assistant-authored pilot benchmark; do not
treat validation loss as accuracy. No claim of automatic visual generation
or deployment integration.

References:
- https://pytorch.org/get-started/previous-versions/
- https://huggingface.co/docs/bitsandbytes/v0.46.0/installation
- https://huggingface.co/docs/peft/developer_guides/quantization

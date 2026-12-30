"""Shared setup for local text-only QLoRA and its evaluation."""
import getpass
import json
import math
import os
from pathlib import Path
from check_data import ROOT

MODEL_ID = "google/gemma-3-1b-it"
OUT = ROOT / "outputs" / "gemma3_1b_local"
SEED = 42
MAX_LENGTH = 512
MAX_NEW_TOKENS = 512

def gpu_check():
    import torch
    if not torch.cuda.is_available():
        raise RuntimeError("CUDA GPU not available. Check CUDA wheel and NVIDIA driver.")
    free,total=torch.cuda.mem_get_info()
    print("GPU:",torch.cuda.get_device_name(0),
          "free/total GiB:",round(free/2**30,2),round(total/2**30,2),flush=True)
    if free < 2.7 * 2**30:
        raise RuntimeError("Less than 2.7 GiB free: unload Ollama models and close GPU-heavy apps.")
    dtype=torch.bfloat16 if torch.cuda.is_bf16_supported(including_emulation=False) else torch.float16
    return dtype

def token():
    from huggingface_hub import get_token
    value=os.getenv("HF_TOKEN") or get_token()
    if not value:
        value=getpass.getpass("Hugging Face read token (hidden): ").strip()
    if not value:
        raise RuntimeError("Accept Gemma terms and supply a Hugging Face read token.")
    return value

def load_quantized(revision=None, train=False):
    from huggingface_hub import HfApi
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig, set_seed
    dtype=gpu_check()
    set_seed(SEED)
    secret=token()
    if revision is None:
        revision=HfApi(token=secret).model_info(MODEL_ID).sha
    if not revision:
        raise RuntimeError("Cannot pin model revision")
    print("Model:", MODEL_ID, "revision:",revision, "dtype:",dtype,flush=True)
    tok=AutoTokenizer.from_pretrained(MODEL_ID, revision=revision,token=secret)
    assert tok.pad_token_id is not None
    tok.padding_side="right"
    quant=BitsAndBytesConfig(load_in_4bit=True,bnb_4bit_quant_type="nf4",
                            bnb_4bit_use_double_quant=True,bnb_4bit_compute_dtype=dtype)
    model=AutoModelForCausalLM.from_pretrained(
        MODEL_ID,revision=revision,token=secret,quantization_config=quant,
        torch_dtype=dtype,device_map={"":0},attn_implementation="eager")
    return model,tok,revision,dtype

def prepare_base(model,dtype):
    """Identical frozen base preparation for both training and comparison."""
    from peft import prepare_model_for_kbit_training
    model.config.use_cache=False
    model=prepare_model_for_kbit_training(
        model,use_gradient_checkpointing=True,
        gradient_checkpointing_kwargs={"use_reentrant":False})
    # PEFT promotes frozen embeddings to fp32. Revert the tied, frozen
    # embedding/head weight to the compute dtype to reduce 4-GB VRAM use.
    embeddings=model.get_input_embeddings()
    head=model.get_output_embeddings()
    if embeddings.weight is not head.weight:
        raise RuntimeError("Expected tied input/output embeddings; inspect model architecture.")
    assert not embeddings.weight.requires_grad
    embeddings.to(dtype=dtype)
    assert embeddings.weight is head.weight
    return model

def render(tok,system,question,answer=None):
    # Gemma chat templates may not accept a standalone system role.
    # Fold instruction into the user message consistently in every split.
    msgs=[{"role":"user","content":system+"\n\nStudent question:\n"+question}]
    if answer is not None:
        msgs.append({"role":"assistant","content":answer})
    text=tok.apply_chat_template(msgs,tokenize=False,add_generation_prompt=answer is None)
    return tok(text,add_special_tokens=False)["input_ids"]

def encode(tok,row,max_length=MAX_LENGTH):
    system,question,answer=[m["content"] for m in row["messages"]]
    prompt=render(tok,system,question)
    full=render(tok,system,question,answer)
    assert full[:len(prompt)]==prompt, f"Chat template mismatch: {row['id']}"
    if len(full)>max_length:
        raise ValueError(f"Sequence {row['id']} has {len(full)} tokens; max={max_length}. No silent truncation.")
    assert len(full)>len(prompt)
    return {"input_ids":full,"attention_mask":[1]*len(full),
            "labels":[-100]*len(prompt)+full[len(prompt):]}

def make_collator(tok):
    import torch
    def collate(batch):
        length=max(len(x["input_ids"]) for x in batch)
        return {key:torch.tensor([x[key]+[pad]*(length-len(x[key])) for x in batch],dtype=torch.long)
                for key,pad in (("input_ids",tok.pad_token_id),("attention_mask",0),("labels",-100))}
    return collate

def write_json(path,value):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(value,indent=2,ensure_ascii=False),encoding="utf-8")

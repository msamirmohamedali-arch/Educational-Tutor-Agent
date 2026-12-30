"""Run a one-example GPU smoke test, or a fixed local 1B QLoRA pilot."""
import argparse
import gc
import math
from check_data import load_data,hashes
from lora_common import (MODEL_ID, OUT, SEED, MAX_LENGTH, load_quantized,
                         prepare_base,encode,make_collator,write_json)

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--smoke",action="store_true",help="One genuine backward pass; no adapter saved.")
    parser.add_argument("--max-length",type=int,default=MAX_LENGTH)
    args=parser.parse_args()
    train,val,test,system=load_data()
    import torch
    import bitsandbytes,transformers,peft,accelerate
    from peft import LoraConfig,get_peft_model
    from transformers import Trainer,TrainingArguments
    if not args.smoke and (OUT/"adapter"/"adapter_config.json").exists():
        raise RuntimeError("Existing completed adapter found; back up/rename this experiment folder first.")
    model,tok,revision,dtype=load_quantized(train=True)
    print("Tokenizing training and validation; test not tokenized for optimization.",flush=True)
    train_ds=[encode(tok,r,args.max_length) for r in train]
    val_ds=[encode(tok,r,args.max_length) for r in val]
    print("Max training tokens:",max(len(r["input_ids"]) for r in train_ds))
    print("Max validation tokens:",max(len(r["input_ids"]) for r in val_ds))
    model=prepare_base(model,dtype)
    targets=[name for name,module in model.named_modules()
             if name.split(".")[-1] in {"q_proj","v_proj"}
             and isinstance(module,bitsandbytes.nn.Linear4bit)]
    assert targets,"No quantized language attention targets found"
    model=get_peft_model(model,LoraConfig(
        r=4,lora_alpha=8,lora_dropout=0.05,bias="none",
        target_modules=targets,task_type="CAUSAL_LM"))
    model.print_trainable_parameters()
    assert all("lora_" in n for n,p in model.named_parameters() if p.requires_grad)
    collate=make_collator(tok)
    # Longest example tests the approximate worst-case training memory.
    sample=max(train_ds+val_ds,key=lambda r:len(r["input_ids"]))
    model.train()
    batch={k:v.to("cuda:0") for k,v in collate([sample]).items()}
    with torch.autocast("cuda",dtype=dtype):
        out=model(**batch)
        loss=out.loss
    assert math.isfinite(float(loss.detach()))
    loss.backward()
    grads=[p.grad for p in model.parameters() if p.requires_grad and p.grad is not None]
    assert grads and all(bool(torch.isfinite(g).all()) for g in grads)
    print("GPU FORWARD/BACKWARD PASS; loss:",float(loss.detach()),flush=True)
    model.zero_grad(set_to_none=True)
    del batch,out,loss,grads
    gc.collect(); torch.cuda.empty_cache()
    if args.smoke:
        print("SMOKE COMPLETE. No training run or adapter saved.")
        return
    # The smoke backward pass did not update weights.
    config=TrainingArguments(
        output_dir=str(OUT/"trainer"),num_train_epochs=2,
        learning_rate=1e-4,per_device_train_batch_size=1,
        per_device_eval_batch_size=1,gradient_accumulation_steps=4,
        optim="adamw_torch",warmup_ratio=0.05,lr_scheduler_type="linear",
        max_grad_norm=0.3,gradient_checkpointing=True,
        gradient_checkpointing_kwargs={"use_reentrant":False},
        bf16=dtype==torch.bfloat16,fp16=dtype==torch.float16,
        eval_strategy="epoch",save_strategy="no",logging_steps=1,
        logging_nan_inf_filter=False,prediction_loss_only=True,eval_accumulation_steps=1,
        remove_unused_columns=False,label_names=["labels"],report_to="none",
        seed=SEED,data_seed=SEED)
    trainer=Trainer(model=model,args=config,train_dataset=train_ds,
                   eval_dataset=val_ds,data_collator=collate)
    before=trainer.evaluate()["eval_loss"]
    assert math.isfinite(before)
    result=trainer.train()
    assert math.isfinite(result.training_loss)
    assert all(math.isfinite(float(x["loss"])) for x in trainer.state.log_history if "loss" in x)
    after=trainer.evaluate()["eval_loss"]
    assert math.isfinite(after)
    OUT.mkdir(parents=True,exist_ok=True)
    model.save_pretrained(OUT/"adapter",safe_serialization=True)
    tok.save_pretrained(OUT/"adapter")
    write_json(OUT/"training_log.json",trainer.state.log_history)
    write_json(OUT/"run_summary.json",{
        "model":MODEL_ID,"revision":revision,"seed":SEED,"gpu":torch.cuda.get_device_name(),
        "dtype":str(dtype),"quantization":"nf4 double quantization","rank":4,"alpha":8,
        "target_modules":targets,"epochs":2,"learning_rate":1e-4,
        "max_length":args.max_length,"gradient_accumulation":4,
        "versions":{"torch":torch.__version__,"transformers":transformers.__version__,
                    "peft":peft.__version__,"accelerate":accelerate.__version__,
                    "bitsandbytes":bitsandbytes.__version__},
        "data_sha256":hashes(),"counts":{"train":len(train),"validation":len(val),"test":len(test)},
        "validation_loss":{"before":before,"after":after},"train_loss":result.training_loss,
        "test_scored":False,"limitation":"Small text-only pilot, not an evaluation of the deployed Gemma 4B vision model."
    })
    print("TRAINING COMPLETE:",OUT,flush=True)

if __name__=="__main__":
    main()

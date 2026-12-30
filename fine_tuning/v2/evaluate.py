"""Generate paired held-out predictions and a blind rubric sheet."""
import csv
import json
import random
import gc
from check_data import load_data,hashes
from lora_common import (OUT,MODEL_ID,SEED,MAX_NEW_TOKENS,load_quantized,
                         prepare_base,render,write_json)

def main():
    from peft import PeftModel
    import torch
    _,_,test,system=load_data()
    run=json.loads((OUT/"run_summary.json").read_text(encoding="utf-8"))
    assert run["model"]==MODEL_ID and run["data_sha256"]==hashes(),"Experiment/dataset mismatch"
    model,tok,revision,dtype=load_quantized(run["revision"])
    assert str(dtype)==run["dtype"],"Use the same compute dtype as training"
    model=prepare_base(model,dtype)
    model=PeftModel.from_pretrained(model,str(OUT/"adapter"),is_trainable=False)
    model.gradient_checkpointing_disable()
    model.eval()
    gc.collect();torch.cuda.empty_cache()
    def generate(q):
        ids=render(tok,system,q)
        input_ids=torch.tensor([ids],device="cuda:0",dtype=torch.long)
        with torch.inference_mode(),torch.autocast("cuda",dtype=dtype):
            result=model.generate(input_ids=input_ids,attention_mask=torch.ones_like(input_ids),
                                  do_sample=False,max_new_tokens=MAX_NEW_TOKENS,
                                  use_cache=True,pad_token_id=tok.pad_token_id)
        answer=result[0,len(ids):]
        return tok.decode(answer,skip_special_tokens=True).strip(),int(answer.numel())
    def predict(path):
        records=[]
        with path.open("w",encoding="utf-8") as f:
            for i,row in enumerate(test,1):
                answer,count=generate(row["question"])
                record={"id":row["id"],"topic":row["topic"],"question":row["question"],
                        "answer":answer,"generated_tokens":count,"hit_token_limit":count>=MAX_NEW_TOKENS}
                records.append(record)
                f.write(json.dumps(record,ensure_ascii=False)+"\n")
                f.flush()
                print(path.stem,i,"/",len(test),flush=True)
        return records
    with model.disable_adapter():
        baseline=predict(OUT/"baseline_answers.jsonl")
    tuned=predict(OUT/"finetuned_answers.jsonl")
    rng=random.Random(SEED); key={}
    with (OUT/"blind_rubric.csv").open("w",encoding="utf-8-sig",newline="") as f:
        w=csv.writer(f)
        w.writerow(["id","topic","question","reference_answer","criterion_1","criterion_2","criterion_3",
                    "answer_A","answer_B","A1","A2","A3","B1","B2","B3","review_notes"])
        for row,b,t in zip(test,baseline,tuned):
            assert row["id"]==b["id"]==t["id"]
            swap=rng.choice([True,False])
            a,z=(t,b) if swap else (b,t)
            key[row["id"]]={"A":"finetuned" if swap else "base","B":"base" if swap else "finetuned"}
            w.writerow([row["id"],row["topic"],row["question"],row["reference_answer"],*row["rubric"],
                        a["answer"],z["answer"],"","","","","","",""])
    write_json(OUT/"rubric_key.json",key)
    write_json(OUT/"evaluation_summary.json",{
        "model":MODEL_ID,"revision":revision,"test_n":len(test),
        "generation":{"max_new_tokens":MAX_NEW_TOKENS,"do_sample":False},
        "base_answers":len(baseline),"finetuned_answers":len(tuned),
        "token_limit_hits":{"base":sum(x["hit_token_limit"] for x in baseline),
                            "finetuned":sum(x["hit_token_limit"] for x in tuned)},
        "rubric_scores":"pending independent human grading",
        "validation_loss":run["validation_loss"],
        "note":"Frozen base vs enabled adapter on identical checkpoint and generation settings. No test used for tuning."
    })
    print("EVALUATION GENERATION COMPLETE; score the blind rubric before opening the key.")

if __name__=="__main__":
    main()

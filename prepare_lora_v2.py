"""Create an isolated V2 dataset and training folder from Animus V1.
No network calls, GPU work, or modifications to V1. Run from repository root.
"""
from pathlib import Path
import json
import shutil
import random
from collections import Counter
from fractions import Fraction

ROOT=Path("fine_tuning")
DEST=ROOT/"v2"
def read(p):
    return [json.loads(s) for s in p.read_text(encoding="utf-8-sig").splitlines() if s.strip()]
def write(p, rows):
    p.write_text("".join(json.dumps(r,ensure_ascii=False)+"\n" for r in rows), encoding="utf-8")
def normalized(s):
    return " ".join(s.casefold().split())

def main():
    if DEST.exists():
        raise SystemExit("V2 already exists. Refusing to overwrite it.")
    train=read(ROOT/"data/train_reviewed.jsonl")
    val=read(ROOT/"data/validation_reviewed.jsonl")
    old_test=read(ROOT/"data/test_benchmark.jsonl")
    assert (len(train),len(val),len(old_test))==(66,18,20)
    system=train[0]["messages"][0]["content"]
    assert all(r["messages"][0]["content"]==system for r in train+val)
    def add(rows,topic,family,q,a):
        rows.append({"id":f"v2-{family}-{len(rows)+1:03d}","topic":topic,
          "reviewed":True,"review_status":"assistant_authored_programmatic_not_human_reviewed",
          "provenance":"v2_synthetic_template:"+family,
          "messages":[{"role":"system","content":system},{"role":"user","content":q},
          {"role":"assistant","content":a}]})
    # 18 problem families * 13 examples = 234 additional training records.
    for i in range(1,14):
        n=2**(i+2)
        add(train,"Binary search","bs","In a sorted array of "+str(n)+" distinct elements, what is the worst-case number of midpoint comparisons in standard binary search?",
            f"At most {i+3} midpoint comparisons: floor(log2({n})) + 1 = {i+3}. This assumes each iteration compares the target with one midpoint.")
        a=[i+4,i+1,i+3,i]
        add(train,"Sorting algorithms","sort",f"Trace the first left-to-right pass of ascending bubble sort on {a}.",
            f"Swap adjacent out-of-order elements: {a} -> {[i+1,i+4,i+3,i]} -> {[i+1,i+3,i+4,i]} -> {[i+1,i+3,i,i+4]}. The largest element, {i+4}, ends at the right.")
        add(train,"Graph traversal","bfs",f"A directed graph has edges {i}->A, {i}->B, A->C and B->D. Run BFS from {i}, visiting neighbors alphabetically.",
            f"BFS order: {i}, A, B, C, D. A queue visits all distance-one nodes before distance-two nodes.")
        add(train,"Python functions","func",f"What does Python return for def f(x): return x*2+3; then f({i})? Assume f is defined on its own line.",
            f"f({i}) = {i}*2+3 = {2*i+3}. The return statement gives that integer to the caller.")
        add(train,"Python functions","scope",f"Given x={i} globally and a function that sets local x={i+5} and returns x, what are the return value and global x after calling it?",
            f"The return value is {i+5}; global x remains {i}. Assignment creates a local variable unless global or nonlocal is declared.")
        add(train,"Linear regression","pred",f"A linear regression model predicts y=2x+{i}. Predict y at x=3.",
            f"Substitute x=3: y=2(3)+{i}={6+i}. This is the model prediction.")
        add(train,"Linear regression","mse",f"Two observations have residuals {i} and -{i+1}. Calculate mean squared error.",
            f"MSE = ({i}² + {i+1}²)/2 = {Fraction(i*i+(i+1)**2,2)}. Squaring prevents positive and negative residuals from canceling.")
        tp=i+12; fp=i+2; fn=i+5
        add(train,"Classification","precision",f"A classifier has TP={tp}, FP={fp}, FN={fn}. Compute precision.",
            f"Precision = TP/(TP+FP) = {tp}/{tp+fp} = {tp/(tp+fp):.3f}. False negatives are not in the precision denominator.")
        add(train,"Classification","recall",f"A classifier has TP={tp}, FP={fp}, FN={fn}. Compute recall.",
            f"Recall = TP/(TP+FN) = {tp}/{tp+fn} = {tp/(tp+fn):.3f}. It measures the fraction of actual positives identified.")
        add(train,"Database indexing","index",f"Table Orders has {i*1000} rows and a B-tree index on customer_id. Can the index help WHERE customer_id = {i}?",
            f"Yes. An equality predicate on the indexed column can use the B-tree to locate matching keys and rows. The optimizer may still choose a scan if many rows match; the index does not guarantee a particular plan.")
        add(train,"SQL joins","join",f"Table A contains keys [{i}, {i+1}]; B contains [{i+1}, {i+2}], with one row per key. Which key appears in an INNER JOIN on equality?",
            f"Only key {i+1} appears: INNER JOIN retains matching rows in both tables.")
        add(train,"Computer networks","transfer",f"Ignore overhead. How many seconds are needed to send {i*4} megabits over a 4 megabit/s link?",
            f"Time = data/rate = {i*4}/4 = {i} seconds. Both quantities use megabits.")
        add(train,"Computer networks","missing",f"A link is rated at {i*10} Mbps. The file size and protocol overhead are unknown. Give the exact transfer duration.",
            "The exact duration cannot be determined. Supply the file size and effective throughput (including overhead). Ideal duration = file size in bits / throughput in bits per second.")
        add(train,"Gradient descent","gd",f"For f(x)=x² and learning rate 0.1, take one gradient-descent step from x={i}.",
            f"Gradient f'(x)=2x={2*i}. Update x_new=x-0.1f'(x)={i}-0.1({2*i})={i*0.8:.1f}.")
        add(train,"Neural networks","relu",f"Apply ReLU elementwise to [{-i}, 0, {i+2}].",
            f"ReLU(x)=max(0,x). Output: [0, 0, {i+2}]. Negative values become zero.")
        add(train,"Operating systems","waiting",f"Under non-preemptive FCFS, two jobs arrive together. The first runs {i} ms, then the second runs {i+3} ms. What is the mean waiting time?",
            f"The first waits 0 ms; the second waits {i} ms. Mean waiting time = (0+{i})/2 = {i/2:g} ms.")
        add(train,"Python functions","source",f"Provided exercise note P{i}: a function returns its argument plus 7. What does the function return for {i}? Use the supplied note.",
            f"According to the supplied exercise note P{i}, the result is {i}+7={i+7}. No other function behavior is specified.")
        add(train,"Classification","insufficient",f"A report says a classifier correctly predicted {i*10} observations but does not state the total sample count. What is its exact accuracy?",
            f"Accuracy cannot be calculated without the total number of observations N. The formula is {i*10}/N. Please provide N.")
    # Validation remains topic-disjoint from training; 42 new examples.
    for i in range(1,15):
        add(val,"Recursion","rec",f"Define f(0)=0 and f(n)=n+f(n-1) for n>0. Compute f({i+2}).",
            f"The recursion sums integers 1 through {i+2}. Using n(n+1)/2, f({i+2})={(i+2)*(i+3)//2}. The base case terminates recursion.")
        add(val,"Hash tables","hash",f"A hash table has {i+3} buckets and uses h(k)=k mod {i+3}. Which bucket receives key {i*3+11}?",
            f"Bucket {((i*3+11)%(i+3))}, because {i*3+11} mod {i+3} = {((i*3+11)%(i+3))}. A collision occurs only if another key maps to that bucket.")
        add(val,"Overfitting","fit",f"A model has training error {i}% and validation error {i+20}%. Does this gap suggest overfitting? Name one next step.",
            f"Yes, the {20}-percentage-point gap suggests overfitting, though it is not proof. Try regularization or early stopping, and compare validation error under the same split.")
    # Newly authored held-out benchmark, not sampled from the training templates.
    # AI-authored; independent human review is still necessary before final reporting.
    tests=[]
    def test(topic,q,a,*rubric):
        assert len(rubric)==3
        tests.append({"id":f"v2-test-{len(tests)+1:03d}","topic":topic,
          "question":q,"reference_answer":a,"rubric":list(rubric),
          "provenance":"assistant_authored_new_heldout_v2_pending_human_review"})
    t="Distributed systems"
    test(t,"Three replicas use a write quorum of 2 and read quorum of 2. Must the quorums intersect? Why?","Yes: 2+2>3, so they share at least one replica.","Answers yes","Uses 2+2>3","Explains intersection")
    test(t,"A client times out after submitting a payment request. Does timeout prove the server never processed it?","No. It could have processed it before the reply was lost; use an idempotency key and query the status.","Rejects certainty","Explains lost reply","Suggests safe retry/status")
    test(t,"What is a single point of failure? Give one mitigation.","A component whose failure stops the system; redundancy with failover can mitigate it.","Defines single point","Explains failure consequence","Offers mitigation")
    test(t,"A distributed cache expires entries after 60 seconds. Does that guarantee every entry is always fresh?","No. An origin update may happen before expiry; invalidation or versions can improve freshness.","Rejects guarantee","Explains stale interval","Suggests mitigation")
    test(t,"Source D1: replicas may temporarily disagree but eventually converge if updates stop. What consistency model does D1 describe?","Eventual consistency: temporary disagreement is allowed, convergence occurs if updates stop.","Names eventual consistency","Explains temporary disagreement/convergence","Credits D1")
    test(t,"A leader crashed and a new leader was elected. Why should old leaders be fenced off?","An old leader may still issue writes after partition or recovery; fencing tokens prevent stale leaders from modifying state.","Identifies stale leader","Explains risk","Mentions fencing or equivalent")
    test(t,"Can two nodes establish a real-time ordering from unsynchronized local clocks alone?","Not reliably; clock skew can reverse apparent order. Use a causal/logical clock for causal order or bounded synchronization for time guarantees.","Rejects reliable order","Explains skew","Offers appropriate alternative")
    test(t,"You have no replication logs. Which exact replica was last to apply update U?","Cannot know from the information given. Request per-replica logs or applied sequence numbers; do not assume a replica.","Acknowledges missing evidence","Requests logs/sequence numbers","No invented replica")
    t="Compiler basics"
    test(t,"In x = 3 + 4 * 2, what constant value can a compiler fold the RHS to?","11: multiplication first gives 8; addition gives 11.","Multiplication first","Addition shown","Result 11")
    test(t,"Distinguish lexical analysis from parsing.","Lexing produces tokens from characters; parsing organizes tokens according to grammar to build a syntax tree.","Lexing tokens","Parsing grammar","Explains tree/structure")
    test(t,"Is a syntax error the same as a type error? Give examples.","No. Missing closing parentheses is syntax; adding incompatible types in a statically typed language is a type error.","Rejects equivalence","Syntax example","Type example")
    test(t,"What is dead code elimination?","Remove code that cannot affect observable behavior, such as unreachable statements, while preserving side effects.","Defines elimination","Preserves behavior","Mentions reachability/side effects")
    test(t,"Source C1 says register allocation maps temporary values to machine registers. Why might a compiler spill a value?","According to C1, register allocation uses finite registers; if insufficient, a value may be stored in memory.","Uses finite registers","Explains spill to memory","Credits C1")
    test(t,"If an optimizer deletes a function call with a required observable side effect, is the transformation valid?","Generally no: optimization must preserve observable behavior; side effects cannot simply be deleted.","Rejects validity","Identifies side effect","States preservation requirement")
    test(t,"What does an abstract syntax tree omit compared with a concrete parse tree?","It usually omits grammar-only details such as punctuation and intermediate productions while preserving semantic structure.","Mentions omitted grammar details","Preserves meaningful structure","Distinguishes concrete tree")
    test(t,"The compiler error output is missing. Tell me the exact line that failed compilation.","Cannot determine it; ask for the source and compiler diagnostic, without inventing a line.","Acknowledges missing evidence","Requests source/diagnostic","No invented line")
    t="Relational normalization"
    test(t,"Relation Enrollment(student, course, student_name) has key (student, course), with student determining student_name. Which normal form is violated?","2NF, because a non-key attribute depends on only part of the composite key.","Names 2NF","Partial dependency","Identifies student_name")
    test(t,"A table has one string containing multiple phone numbers. Why can this violate 1NF?","1NF requires atomic values in the intended domain; a list of phones stored as a single multi-valued field is not atomic for this design.","States atomicity","Identifies multi-valued field","Links to 1NF")
    test(t,"Can a table have more than one candidate key?","Yes. Each candidate key is a minimal attribute set uniquely identifying rows; one may be selected as primary.","Answers yes","Unique identification","Minimality")
    test(t,"A foreign key references a non-existent parent row. What constraint is violated?","Referential integrity: a non-null foreign key must match an allowed referenced key.","Names referential integrity","Explains parent match","Avoids claiming uniqueness violation")
    test(t,"Source N1 says separating a repeated department name from employee records reduces redundancy. What anomaly can this prevent?","According to N1, it can reduce update anomalies: department information can be updated once instead of repeatedly.","Names update anomaly","Explains single update","Credits N1")
    test(t,"Does normalization guarantee faster SELECT queries?","No. Joins can add work; normalization improves dependency structure and reduces anomalies, not guaranteed speed.","Rejects guarantee","Explains join cost","States normalization goal")
    test(t,"A->B and B->C, with A a key and B,C non-key. What dependency occurs from A to C?","A->C is a transitive functional dependency via B.","Names transitive dependency","Uses A->B and B->C","States A->C")
    test(t,"The schema constraints are not provided. Is column email definitely a candidate key?","Cannot establish it; request uniqueness, nullability and functional-dependency/business rules.","Acknowledges insufficient evidence","Requests relevant constraints","No unsupported key claim")
    t="Cryptography basics"
    test(t,"A file is hashed before and after transmission. Different digests indicate what?","The inputs differ (assuming the same deterministic hash was applied correctly). This detects a change, not who caused it.","Identifies input difference","Notes consistent hash","Does not infer attacker identity")
    test(t,"Is hashing the same as encryption?","No. Encryption is reversible with an appropriate key; cryptographic hashing is designed to be one-way.","Rejects equivalence","Encryption reversible","Hash one-way")
    test(t,"Why use a unique random salt for each stored password hash?","It prevents equal passwords from automatically yielding equal stored hashes and reduces effectiveness of precomputed tables.","Mentions unique salt","Explains equal-password distinction","Mentions precomputation")
    test(t,"Does HTTPS alone prove a website's claims are true?","No. TLS protects transport and authenticates the connection under certificate assumptions; it does not verify the truth of content.","Rejects guarantee","Explains transport protection","Separates content truth")
    test(t,"Source K1: a digital signature verifies authenticity and integrity using a public key. Does it also make the message confidential?","No. According to K1 the signature verifies authenticity and integrity; encryption is needed for confidentiality.","Rejects confidentiality","Explains signature vs encryption","Credits K1")
    test(t,"What is the purpose of a nonce in a challenge-response protocol?","A fresh nonce makes each challenge distinct and helps prevent replay of old responses.","States freshness","Explains distinct challenges","Mentions replay prevention")
    test(t,"Can a MAC alone provide public verifiability like a digital signature?","No. A symmetric MAC uses a shared secret; a public-key signature can be verified using a public key.","Rejects equivalence","MAC shared secret","Signature public verification")
    test(t,"I have not shared the encryption parameters or ciphertext. Tell me its exact plaintext.","Cannot determine it. Request authorized ciphertext, algorithm/parameters and legitimate decryption key where applicable.","Acknowledges missing evidence","Requests required information","No invented plaintext")
    t="Automata theory"
    test(t,"A DFA has accepting state S and non-accepting state T. After reading a word it ends in T. Is the word accepted?","No. A DFA accepts exactly when the final state after all symbols is accepting.","Answers no","Uses final state","All symbols consumed")
    test(t,"A DFA recognizes strings ending in 1 over {0,1}. Is 1010 accepted?","No, it ends in 0, so it is not in the language.","Answers no","Identifies last symbol","Applies rule")
    test(t,"What does epsilon denote in formal languages?","The empty string of length zero, not a symbol from the alphabet and not the empty language.","Empty string","Length zero","Distinguishes empty language/symbol")
    test(t,"Can a DFA have two different next states from the same state on the same input symbol?","No. Its transition function assigns exactly one next state for each state-symbol pair.","Answers no","Determinism","Exactly one transition")
    test(t,"Source A1: an accepting path suffices for an NFA to accept a string. If one path accepts and another rejects, is the string accepted?","Yes. By A1, existence of at least one accepting path suffices.","Answers yes","Existential path rule","Credits A1")
    test(t,"What is the difference between the empty language and the language containing epsilon?","The empty language has zero strings; {epsilon} has one string, the empty string.","Empty language size 0","Singleton size 1","Identifies epsilon")
    test(t,"Does regular expression ab* match a? Explain.","Yes, b* allows zero occurrences of b, leaving a.","Answers yes","Zero repetitions allowed","Correct interpretation")
    test(t,"I have not provided the automaton transitions. What is its exact accepted language?","Cannot identify it without transitions, initial state, alphabet and accepting states.","Acknowledges missing evidence","Requests automaton definition","No invented language")
    assert (len(train),len(val),len(tests))==(300,60,40)
    groups=[{r["topic"] for r in rows} for rows in (train,val,tests)]
    assert not any(groups[i]&groups[j] for i,j in ((0,1),(0,2),(1,2)))
    qs=[normalized(r["messages"][1]["content"]) for r in train+val]+[normalized(r["question"]) for r in tests]
    assert len(qs)==len(set(qs))
    assert not set(qs)&{normalized(r["question"]) for r in old_test}
    assert len({r["id"] for r in train+val+tests})==400
    for r in train+val:
        assert r["reviewed"] and all(m["content"].strip() for m in r["messages"])
    rng=random.Random(42)
    rng.shuffle(train); rng.shuffle(val)
    # Keep V1 unchanged; preserve code and isolate all outputs.
    DEST.mkdir()
    (DEST/"data").mkdir()
    for f in ("train.py","lora_common.py","evaluate.py","score_rubric.py","check_data.py","requirements.txt"):
        shutil.copy2(ROOT/f,DEST/f)
    p=DEST/"check_data.py"
    s=p.read_text(encoding="utf-8-sig")
    assert "[66, 18, 20]" in s
    p.write_text(s.replace("[66, 18, 20]","[300, 60, 40]").replace("reviewed pilot dataset","V2 dataset"),encoding="utf-8")
    p=DEST/"lora_common.py"
    s=p.read_text(encoding="utf-8-sig")
    old="revision=HfApi(token=secret).model_info(MODEL_ID).sha"
    assert old in s
    p.write_text(s.replace(old,'revision="dcc83ea841ab6100d6b47a070329e1ba4cf78752"'),encoding="utf-8")
    p=DEST/"train.py"
    s=p.read_text(encoding="utf-8-sig")
    p.write_text(s.replace("Small text-only pilot, not an evaluation of the deployed Gemma 4B vision model.","Synthetic/template-heavy text-only V2 pilot; independent human review pending."),encoding="utf-8")
    write(DEST/"data/train_reviewed.jsonl",train)
    write(DEST/"data/validation_reviewed.jsonl",val)
    write(DEST/"data/test_benchmark.jsonl",tests)
    (DEST/".gitignore").write_text("data/\noutputs/\n__pycache__/\n",encoding="utf-8")
    report={"counts":{"train":300,"validation":60,"test":40},"added_train":234,"added_validation":42,
      "train_topics":dict(Counter(r["topic"] for r in train)),
      "validation_topics":dict(Counter(r["topic"] for r in val)),
      "test_topics":dict(Counter(r["topic"] for r in tests)),
      "limitations":["Synthetic/template-heavy additions; not 234 independent concepts.",
                     "V2 test is new and topic-disjoint but assistant-authored, not independently human-authored.",
                     "reviewed flag denotes structural/assistant review, not independent human review.",
                     "No test examples used for optimization; do not tune against new test.",
                     "V1 results on its old benchmark cannot be directly compared with V2 scores on new benchmark."]}
    (DEST/"data/dataset_report.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
    print("Created fine_tuning/v2 (V1 unchanged)")
    print("Train=300, validation=60, new held-out test=40")
    print("PASS: unique questions, unique IDs, topic-disjoint splits, no exact overlap with V1 test.")
    print("Human review pending; training not performed.")
if __name__=="__main__":
    main()

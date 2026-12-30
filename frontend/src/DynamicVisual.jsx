import {useState} from "react";

export default function DynamicVisual({
  courses, initialTopic, initialQuery="", api
}) {
  const [topic,setTopic]=useState(initialTopic);
  const [query,setQuery]=useState(initialQuery);
  const [result,setResult]=useState(null);
  const [step,setStep]=useState(0);
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState("");

  async function generate(e){
    e.preventDefault();
    setBusy(true);
    setResult(null);
    setError("");
    setStep(0);

    try {
      const res=await fetch(`${api}/visualize`,{
        method:"POST",
        headers:{"Content-Type":"application/json"},
        body:JSON.stringify({topic,query:query.trim()})
      });

      const data=await res.json();

      if(!res.ok){
        throw new Error(data.error?.message || "Generation failed");
      }

      setResult(data);
    } catch(e){
      setError(e.message);
    } finally {
      setBusy(false);
    }
  }

  const steps=result?.steps || [];

  return <div className="visual-lab panel">
    <h3>AI Visual Explorer</h3>

    <form onSubmit={generate}>
      <div className="visual-controls">
        <label>Course
          <select value={topic} disabled={busy}
            onChange={e=>{
              setTopic(e.target.value);
              setResult(null);
              setError("");
            }}>
            {courses.map(c=>
              <option key={c.id} value={c.id}>{c.name}</option>
            )}
          </select>
        </label>

        <label>Concept or question
          <input
            value={query}
            disabled={busy}
            maxLength={1000}
            onChange={e=>setQuery(e.target.value)}
            placeholder="e.g. Explain the steps of parallel computing"
            required
          />
        </label>
      </div>

      <button className="primary-button"
        disabled={busy || !topic || !query.trim()}>
        {busy?"Generating from lectures...":"Generate interactive diagram"}
      </button>
    </form>

    {error && <p className="api-error" role="alert">{error}</p>}

    {result?.status==="insufficient" &&
      <p role="status">
        Not enough course evidence to generate a reliable diagram.
      </p>
    }

    {result?.status==="ok" && steps.length>0 &&
      <div>
        <h3 style={{marginTop:20}}>{result.title}</h3>

        <div className="dynamic-flow">
          {steps.map((item,i)=>
            <div key={i}>
              <button
                type="button"
                className={i===step?"dynamic-node active":"dynamic-node"}
                onClick={()=>setStep(i)}
                aria-pressed={i===step}
              >
                {item.label}
              </button>
              {i<steps.length-1 &&
                <div className="dynamic-arrow" aria-hidden="true">↓</div>
              }
            </div>
          )}
        </div>

        <div className="panel" style={{padding:16}}>
          <strong>{steps[step].label}</strong>
          <p>{steps[step].explanation}</p>
          <small>
            Sources: {result.sources
              .filter(s=>steps[step].source_ids.includes(s.id))
              .map(s=>`${s.doc}, p.${s.page}`).join(" • ")}
          </small>
        </div>

        <div className="visual-toolbar">
          <button className="secondary-button" disabled={step===0}
            onClick={()=>setStep(step-1)}>Back</button>

          <button className="primary-button"
            disabled={step===steps.length-1}
            onClick={()=>setStep(step+1)}>Next step</button>

          <span>{step+1} / {steps.length}</span>
        </div>

        <small>AI-generated from course passages. Verify against the original lecture.</small>
      </div>
    }
  </div>;
}

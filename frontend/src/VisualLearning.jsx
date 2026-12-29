import {useEffect,useMemo,useRef,useState} from "react";
import {descent,bubbleSteps,traverse} from "./visualAlgorithms.js";
import {drawSurface,drawLoss,drawGraph} from "./visualCanvas.js";
import "./visualLearning.css";

const options=[["gradient_descent","Gradient descent"],["sorting","Bubble sort"],["graph_traversal","BFS / DFS"]];
function Surface({points,step,rotation}){
  const ref=useRef(null);
  useEffect(()=>{
    drawSurface(ref.current,points,step,rotation);
  },[points,step,rotation]);
  return <canvas ref={ref} width={640} height={340} className="visual-canvas" aria-label="Rotatable projection of a 3D quadratic loss surface and descent trajectory"/>;
}
function LossChart({points,step}) {
  const ref=useRef(null);
  useEffect(()=>{
    drawLoss(ref.current,points,step);
  },[points,step]);
  return <canvas ref={ref} width={640} height={180} className="visual-canvas" aria-label="Loss versus optimization iteration"/>;
}
function GraphPicture({frame}){
  const ref=useRef(null);
  useEffect(()=>{
    drawGraph(ref.current,frame);
  },[frame]);
  return <canvas ref={ref} width={640} height={310} className="visual-canvas" aria-label="Graph nodes showing traversal order"/>;
}
export default function VisualLearning({initialTopic="gradient_descent",compact=false}){
  const [topic,setTopic]=useState(options.some(([id])=>id===initialTopic)?initialTopic:"gradient_descent");
  const [alpha,setAlpha]=useState(.1),[rotation,setRotation]=useState(35),[mode,setMode]=useState("BFS");
  const [values,setValues]=useState([9,3,7,2,6,1]),[step,setStep]=useState(0),[running,setRunning]=useState(false);
  const gd=useMemo(()=>descent(alpha),[alpha]),sort=useMemo(()=>bubbleSteps(values),[values]),walk=useMemo(()=>traverse(mode),[mode]);
  const frames=topic==="gradient_descent"?gd:topic==="sorting"?sort:walk;
  const current=Math.min(step,frames.length-1),frame=frames[current];
  useEffect(()=>{if(!running)return;const id=setInterval(()=>setStep(s=>Math.min(s+1,frames.length-1)),650);return()=>clearInterval(id)},[running,frames.length]);
  useEffect(()=>{if(current>=frames.length-1)setRunning(false)},[current,frames.length]);
  function reset(){setRunning(false);setStep(0)}
  function changeTopic(next){reset();setTopic(next)}
  const maxLoss=gd[0].loss;
  return <div className={`visual-lab panel ${compact?"visual-compact":""}`}>
    <div className="visual-lab-head"><div><h3>Algorithm explorer</h3><p>Interactive teaching example — separate from your quiz results.</p></div>
      <select aria-label="Visualization topic" value={topic} onChange={e=>changeTopic(e.target.value)}>{options.map(([id,name])=><option key={id} value={id}>{name}</option>)}</select></div>
    {topic==="gradient_descent"&&<>
      <div className="visual-controls"><label>Learning rate α <strong>{alpha.toFixed(2)}</strong><input type="range" min=".01" max=".35" step=".01" value={alpha} onChange={e=>{reset();setAlpha(Number(e.target.value))}}/></label>
        <label>Rotate surface <strong>{rotation}°</strong><input type="range" min="-180" max="180" step="5" value={rotation} onChange={e=>setRotation(Number(e.target.value))}/></label></div>
      <Surface points={gd} step={current} rotation={rotation}/><LossChart points={gd} step={current}/>
      <div className="visual-readout"><span>Iteration {current}</span><span>Loss <strong>{frame.loss.toPrecision(5)}</strong></span><span>{frame.loss>maxLoss?"Loss above start — overshooting / divergence":alpha>2/9?"Step size exceeds stable bound for this example": "Descent on the quadratic surface"}</span></div>
      <p className="visual-source">Illustrative computation based on the quadratic example in Lecture 3, pages 26–32. Start (9, 3). Change α to compare the trajectories. Off-surface paths remain visible in the loss chart.</p>
    </>}
    {topic==="sorting"&&<>
      <div className="bar-race" role="img" aria-label={`Array: ${frame.values.join(", ")}`}>{frame.values.map((v,i)=><div key={i} className="bar-slot"><div className={`sort-bar ${frame.pair.includes(i)?"comparing":""}`} style={{height:`${v/10*100}%`}}><span>{v}</span></div><small>{i}</small></div>)}</div>
      <p className="visual-readout">{frame.note}</p><button className="secondary-button" onClick={()=>{reset();setValues(Array.from({length:6},()=>1+Math.floor(Math.random()*9)))}}>New array</button>
    </>}
    {topic==="graph_traversal"&&<>
      <div className="visual-controls"><label>Traversal<select value={mode} onChange={e=>{reset();setMode(e.target.value)}}><option>BFS</option><option>DFS</option></select></label></div>
      <GraphPicture frame={frame}/><p className="visual-readout">{frame.note}</p><p className="visual-source">Visit order: {frame.order.join(" → ")||"Not started"}</p>
    </>}
    <div className="visual-toolbar"><button className="secondary-button" onClick={reset}>Reset</button><button className="secondary-button" disabled={current===0} onClick={()=>{setRunning(false);setStep(Math.max(0,current-1))}}>Back</button><button className="primary-button" onClick={()=>{if(current===frames.length-1)setStep(0);setRunning(!running)}}>{running?"Pause":"Play"}</button><button className="secondary-button" disabled={current===frames.length-1} onClick={()=>{setRunning(false);setStep(current+1)}}>Next step</button><span>{current} / {frames.length-1}</span></div>
  </div>;
}

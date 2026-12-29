import {useEffect,useRef,useState} from "react";

// Optional, data-only explainer response. Never executes generated code.
export function validSurface(spec){
  return spec?.type==="surface" && Array.isArray(spec.z) && spec.z.length>=2 && spec.z.length<=50 &&
    Array.isArray(spec.z[0]) && spec.z[0].length>=2 && spec.z[0].length<=50 &&
    spec.z.every(row=>Array.isArray(row)&&row.length===spec.z[0].length&&row.every(n=>typeof n==="number"&&Number.isFinite(n)&&Math.abs(n)<=1e12));
}
export default function ResponseVisual({spec}){
  const canvas=useRef(null),[angle,setAngle]=useState(35);
  const valid=validSurface(spec);
  useEffect(()=>{
    if(!valid)return;
    const c=canvas.current,ctx=c.getContext("2d"),z=spec.z;
    const vals=z.flat(),lo=Math.min(...vals),hi=Math.max(...vals),range=hi-lo||1;
    const a=angle*Math.PI/180,C=Math.cos(a),S=Math.sin(a);
    const project=(r,j)=>{
      const x=2*j/(z[0].length-1)-1,y=2*r/(z.length-1)-1,h=(z[r][j]-lo)/range;
      return [320+125*(x*C-y*S),230+48*(x*S+y*C)-125*h];
    };
    ctx.clearRect(0,0,c.width,c.height);ctx.fillStyle="#f8fafc";ctx.fillRect(0,0,c.width,c.height);
    const cells=[];
    for(let r=0;r<z.length-1;r++)for(let j=0;j<z[0].length-1;j++)cells.push([r,j]);
    cells.sort((u,v)=>((u[1]-v[1])*S/(z[0].length-1)+(u[0]-v[0])*C/(z.length-1)));
    for(const [r,j] of cells){
      const h=(z[r][j]-lo)/range;ctx.fillStyle=`hsl(${210-60*h},65%,${73-22*h}%)`;ctx.strokeStyle="#ffffff88";
      const pts=[[r,j],[r,j+1],[r+1,j+1],[r+1,j]].map(([i,k])=>project(i,k));
      ctx.beginPath();pts.forEach(([x,y],i)=>i?ctx.lineTo(x,y):ctx.moveTo(x,y));ctx.closePath();ctx.fill();ctx.stroke();
    }
    ctx.fillStyle="#334155";ctx.font="14px sans-serif";ctx.fillText(`z: ${lo.toPrecision(4)} to ${hi.toPrecision(4)} (height normalized)`,20,26);
  },[spec,angle,valid]);
  if(!valid)return null;
  return <div className="visual-lab panel visual-compact"><h3>{typeof spec.title==="string"?spec.title.slice(0,160):"3D surface"}</h3><p>Surface supplied by the explainer. Verify against the cited lecture.</p><label>Rotate: {angle}° <input type="range" min="-180" max="180" step="5" value={angle} onChange={e=>setAngle(Number(e.target.value))}/></label><canvas ref={canvas} width={640} height={320} className="visual-canvas" aria-label="Rotatable projection of a numerical surface"/></div>;
}

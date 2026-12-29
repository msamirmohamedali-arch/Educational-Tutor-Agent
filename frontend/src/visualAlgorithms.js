// Deterministic, bounded, original educational simulations. No model-generated code.
export function descent(alpha, start = [9,3], limit=20) {
  const points=[{x:start[0],y:start[1],loss:(start[0]**2+9*start[1]**2)/2}];
  for(let i=0;i<limit;i++){
    const p=points.at(-1),x=p.x-alpha*p.x,y=p.y-alpha*9*p.y;
    if(!Number.isFinite(x+y)||Math.max(Math.abs(x),Math.abs(y))>1e5) break;
    points.push({x,y,loss:(x*x+9*y*y)/2});
  }
  return points;
}
export function bubbleSteps(values) {
  const a=[...values],steps=[{values:[...a],pair:[],note:'Start with the unsorted array.'}];
  for(let pass=0;pass<a.length-1;pass++){
    let swapped=false;
    for(let j=0;j<a.length-pass-1;j++){
      const l=a[j],r=a[j+1];
      if(l>r){[a[j],a[j+1]]=[r,l];swapped=true;}
      steps.push({values:[...a],pair:[j,j+1],note:l>r?`Compare ${l} and ${r}: swap.`:`Compare ${l} and ${r}: keep order.`});
    }
    if(!swapped)break;
  }
  steps.push({values:[...a],pair:[],note:'Sorted. Every adjacent pair is in ascending order.'});
  return steps;
}
export const graph={A:['B','C'],B:['A','D','E'],C:['A','F'],D:['B'],E:['B','F'],F:['C','E']};
export function traverse(mode,source='A'){
  const pending=[source],seen=new Set(),order=[],steps=[{order:[],frontier:[source],current:null,note:`Start at ${source}.`}];
  while(pending.length){
    const current=mode==='BFS'?pending.shift():pending.pop();
    if(seen.has(current))continue;
    seen.add(current);order.push(current);
    const ns=graph[current].filter(n=>!seen.has(n)&&!pending.includes(n));
    pending.push(...(mode==='DFS'?[...ns].reverse():ns));
    steps.push({order:[...order],frontier:[...pending],current,note:`Visit ${current}. ${mode==='BFS'?'Queue (FIFO)':'Stack (LIFO)'}: ${pending.join(', ')||'empty'}.`});
  }
  return steps;
}

import {graph} from "./visualAlgorithms.js";
const loss=(x,y)=>(x*x+9*y*y)/2;
function trace(ctx,points,color,width=2){
  if(!points.length)return;
  ctx.beginPath();ctx.moveTo(...points[0]);for(const p of points.slice(1))ctx.lineTo(...p);
  ctx.strokeStyle=color;ctx.lineWidth=width;ctx.stroke();
}

export function drawSurface(canvas,points,step,rotation){
    const c=canvas.getContext("2d"),w=canvas.width,h=canvas.height;
    c.clearRect(0,0,w,h);c.fillStyle="#121322";c.fillRect(0,0,w,h);
    const t=rotation*Math.PI/180,cs=Math.cos(t),sn=Math.sin(t);
    const xy=(x,y,z)=>{const a=x*cs-y*sn,b=x*sn+y*cs;return [w/2+a*18,h*.79+b*8-z*.85]};
    const grid=[];
    for(let x=-10;x<=10;x+=1)for(let y=-4;y<=4;y+=1){
      const corners=[[x,y],[x+1,y],[x+1,y+1],[x,y+1]];
      grid.push({sort:corners.reduce((s,[a,b])=>s+(a*sn+b*cs),0)/4,pts:corners.map(([a,b])=>xy(a,b,loss(a,b))),z:loss(x+.5,y+.5)});
    }
    // Painter's algorithm: farther tiles first, then near tiles.
    grid.sort((a,b)=>a.sort-b.sort);
    for(const q of grid){
      c.beginPath();c.moveTo(...q.pts[0]);q.pts.slice(1).forEach(p=>c.lineTo(...p));c.closePath();
      const light=Math.min(48,20+q.z/5);
      c.fillStyle=`hsl(${255-q.z/6} 55% ${light}%)`;c.fill();c.strokeStyle="#a59bdb45";c.lineWidth=.65;c.stroke();
    }
    trace(c,[xy(-11,0,0),xy(11,0,0)],"#8183a4",1);
    trace(c,[xy(0,-5,0),xy(0,5,0)],"#8183a4",1);
    trace(c,[xy(0,0,0),xy(0,0,180)],"#8183a4",1);
    c.fillStyle="#d8d8eb";c.font="13px sans-serif";
    c.fillText("x",...xy(11,0,0));c.fillText("y",...xy(0,5,0));c.fillText("loss",...xy(0,0,180));
    const visible=points.slice(0,step+1).filter(p=>Math.abs(p.x)<=11&&Math.abs(p.y)<=5);
    // Projection always uses actual loss; do not clamp the trajectory into the bowl.
    trace(c,visible.map(p=>xy(p.x,p.y,p.loss)),"#5ce4c4",3);
    visible.forEach((p,i)=>{const [x,y]=xy(p.x,p.y,p.loss);c.beginPath();c.arc(x,y,i===visible.length-1?6:3,0,Math.PI*2);c.fillStyle=i===visible.length-1?"#fff0b2":"#5ce4c4";c.fill();});
    c.fillStyle="#b6b8ce";c.font="12px sans-serif";c.fillText("f(x,y) = (x² + 9y²) / 2",17,25);
}
export function drawLoss(canvas,points,step){
    const c=canvas.getContext("2d"),w=canvas.width,h=canvas.height,L=52,R=18,T=22,B=34;
    c.clearRect(0,0,w,h);c.fillStyle="#121322";c.fillRect(0,0,w,h);
    const max=Math.max(1,...points.slice(0,step+1).map(p=>p.loss));
    const pos=(k,p)=>[L+k/(Math.max(1,points.length-1))*(w-L-R),h-B-p.loss/max*(h-B-T)];
    c.font="11px sans-serif";c.fillStyle="#a8a8be";
    for(let i=0;i<=4;i++){const y=T+(h-B-T)*i/4;trace(c,[[L,y],[w-R,y]],"#35364b",1);c.fillText((max*(1-i/4)).toPrecision(3),4,y+3);}
    trace(c,points.slice(0,step+1).map((p,k)=>pos(k,p)),"#b9a2ff",2.5);
    points.slice(0,step+1).forEach((p,k)=>{const[x,y]=pos(k,p);c.fillStyle="#5ce4c4";c.beginPath();c.arc(x,y,3,0,Math.PI*2);c.fill()});
    c.fillStyle="#c4c5d8";c.fillText("Loss",L,13);c.fillText("Iteration",w-70,h-10);
}
export function drawGraph(canvas,frame){
const coords={A:[320,50],B:[155,140],C:[485,140],D:[85,250],E:[245,250],F:[485,250]};
    const c=canvas.getContext("2d");c.clearRect(0,0,640,310);c.fillStyle="#121322";c.fillRect(0,0,640,310);
    for(const [u,neighbors] of Object.entries(graph))for(const v of neighbors)if(u<v)trace(c,[coords[u],coords[v]],"#646785",2);
    for(const [node,[x,y]] of Object.entries(coords)){
      c.beginPath();c.arc(x,y,25,0,Math.PI*2);c.fillStyle=node===frame.current?"#ad88ff":frame.order.includes(node)?"#317c76":frame.frontier.includes(node)?"#7055bb":"#2b2e45";c.fill();c.strokeStyle="#b7afd2";c.stroke();c.fillStyle="white";c.font="bold 15px sans-serif";c.textAlign="center";c.fillText(node,x,y+5);
    }
}

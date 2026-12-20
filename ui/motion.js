let moving=false,suppressClick=false,settleFrame;
const divider=$('divider');
function split(value){
 const ratio=Math.max(30,Math.min(60,value));
 document.body.style.setProperty('--detail',ratio+'%');divider.setAttribute('aria-valuenow',Math.round(ratio))
}
split(36);
divider.setAttribute('aria-valuemin','30');divider.setAttribute('aria-valuemax','60');
divider.onpointerdown=e=>{divider.setPointerCapture(e.pointerId);moving=true};
divider.onpointermove=e=>{
 if(!divider.hasPointerCapture(e.pointerId))return;
 const rect=divider.parentNode.getBoundingClientRect();
 split((rect.right-e.clientX)*100/rect.width)
};
divider.onlostpointercapture=()=>{moving=false;drawGraph()};
divider.onkeydown=e=>{
 if(['ArrowRight','ArrowLeft'].includes(e.key)){
  e.preventDefault();split(+divider.getAttribute('aria-valuenow')+(e.key==='ArrowRight'?-3:3));drawGraph()
 }
};
function setXY(node,x,y){
 node.x=Math.max(32,Math.min(968,x));node.y=Math.max(32,Math.min(618,y))
}
function relax(node,before){
 if(matchMedia('(prefers-reduced-motion: reduce)').matches||nodes.length>180)return;
 const others=[...node.links].map(i=>nodes[i]);
 let frames=0;
 function step(){
  if(near||view!=='Graph'||!nodes.includes(node)||drag||++frames>36)return;
  let energy=0;
  for(const n of others){
   const dx=n.x-node.x,dy=n.y-node.y,d=Math.max(1,Math.hypot(dx,dy));
   const target=Math.max(70,Math.min(260,Math.hypot(before.get(n.id)[0]-before.get(node.id)[0],before.get(n.id)[1]-before.get(node.id)[1])));
   const k=(target-d)*.09/d;
   let vx=dx*k+(before.get(n.id)[0]-n.x)*.05,vy=dy*k+(before.get(n.id)[1]-n.y)*.05;
   for(const p of nodes){
    if(p===n)continue;
    const ax=n.x-p.x,ay=n.y-p.y,dist=Math.max(1,Math.hypot(ax,ay));
    if(dist<59){vx+=.13*ax*(59-dist)/dist;vy+=.13*ay*(59-dist)/dist}
   }
   setXY(n,n.x+vx,n.y+vy);energy+=Math.abs(vx)+Math.abs(vy)
  }
  drawGraph();
  if(energy>.8)settleFrame=requestAnimationFrame(step)
 }
 step()
}
svg.onpointerdown=e=>{
 if(e.button!==0||drag)return;
 cancelAnimationFrame(settleFrame);suppressClick=false;
 const id=e.target.closest('[data-id]')?.dataset.id;
 drag={id:e.pointerId,x:e.clientX,y:e.clientY,pan:[...pan],node:id===undefined?null:nodes[+id]};
 if(drag.node)drag.before=new Map(nodes.map(n=>[n.id,[n.x,n.y]]));
 svg.setPointerCapture(e.pointerId);moving=true
};
svg.onpointermove=e=>{
 if(!drag||e.pointerId!==drag.id)return;
 const dx=e.clientX-drag.x,dy=e.clientY-drag.y;
 if(!drag.moved&&Math.hypot(dx,dy)<5)return;
 drag.moved=true;
 const factor=1/svg.getScreenCTM().a;
 if(drag.node&&!near){
  const [x,y]=drag.before.get(drag.node.id);
  setXY(drag.node,x+dx*factor/zoom,y+dy*factor/zoom);drawGraph()
 }else{pan=[drag.pan[0]+dx*factor,drag.pan[1]+dy*factor];transform()}
};
svg.onpointerup=svg.onpointercancel=svg.onlostpointercapture=e=>{
 if(!drag||drag.id!==e.pointerId)return;
 const action=drag;drag=null;moving=false;suppressClick=true;
 if(e.type==='pointerup'&&action.node){
  if(!action.moved)select(action.node);
  else if(!near)relax(action.node,action.before)
 }
 setTimeout(()=>suppressClick=false,0)
};

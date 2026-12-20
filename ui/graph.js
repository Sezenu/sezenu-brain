function reset(){zoom=1;pan=[0,0];transform()}
function transform(){svg.querySelector('g')?.setAttribute('transform','translate('+(500+pan[0])+' '+(325+pan[1])+') scale('+zoom+') translate(-500 -325)')}
function select(n,back=false){
 if(!$("board").hidden)changeView("Graph");
 if(n!==current&&!back)stack.push(current);current=n;
 $('q').value='';if(near)reset();render();if(mobile.matches)$('name').closest('aside').scrollIntoView({block:'start'})
}
window.matchMedia('(max-width:630px)').addEventListener('change',()=>{if(current)render()});
function render(){
 $('back').disabled=!stack.length;
 $('global').setAttribute('aria-pressed',String(!near));$('local').setAttribute('aria-pressed',String(near));
 $('name').textContent=current.name;noteChanged();
 $('editNote').hidden=!(features.editable===current.project&&current.kind==='note'&&!current.name.startsWith('Inbox - ')&&current.path.split('/').length===3);
 $('story').textContent=['File · '+current.path,'Recorded · '+(fieldValue(current,'Created')||'Unknown'),
   ...['Source','Captured','Agent','Adapter','Supersedes'].map(k=>fieldValue(current,k)?k+' · '+fieldValue(current,k):'').filter(Boolean),
   ...Array.from(current.links,i=>'↔ '+nodes[i].path)].join('\n');
 suggest();
 $('kind').textContent=current.replaced?'Superseded':current.kind;$('path').textContent=current.path;
 renderTrail();
 $('legend').value=groups.includes(current.project)?current.project:'';choices.sync($('legend'));
 $('count').textContent='Connections  /  '+current.links.size;$('links').replaceChildren();
 for(let id of current.links){
  $('links').append(noteLink(nodes[id]));
 }
 if(!current.links.size)$('links').textContent=liveMode?'Add [[Note title]] to this Markdown file to connect it.':'Add [[Note title]] to a Markdown file, then reopen the folder.';
 $('name').closest('aside').scrollTop=0;
 drawGraph();
}
function drawGraph(){
 svg.replaceChildren();let layer=make('g');transform();
 let active=near?[current,...Array.from(current.links,id=>nodes[id])]:nodes;
 const originalCount=active.length;
 if(originalCount>500){
  const ordered=active.filter(n=>n!==current).sort((a,b)=>
    Number(current.links.has(b.id))-Number(current.links.has(a.id))||
    Number(b.kind==='Project')-Number(a.kind==='Project')||b.links.size-a.links.size||a.id-b.id);
  active=[current,...ordered.slice(0,499)];
 }
 $('stats').textContent=nodes.length+' notes  ·  '+nodes.reduce((a,n)=>a+n.links.size,0)/2+' links'+
   (originalCount>active.length?'  ·  Showing '+active.length+' nodes':'');
 let xy=new Map(active.map((n,i)=>{let a=(i-1)*2*Math.PI/(active.length-1||1);return [n.id,near?(i===0?[500,315]:[500+310*Math.cos(a),315+226*Math.sin(a)]):[n.x,n.y]]}));
 let edges=[],labels=[];
 const hitSize=Math.min(54,Math.max(15,21/(svg.getScreenCTM()?.a||1)/zoom));
 for(const n of active)for(let j of n.links){
   if(j<=n.id||!xy.has(j))continue;
   let hot=n===current||j===current.id;
   edges.push({i:n.id,j,hot})
 }
 for(let e of edges.sort((a,b)=>Number(a.hot)-Number(b.hot)).slice(-2000)){
   let [x,y]=xy.get(e.i),[u,v]=xy.get(e.j);
   make('line',{x1:x,y1:y,x2:u,y2:v,stroke:e.hot?'var(--accent)':'var(--muted)',
                opacity:e.hot?.92:nodes.length>120?.15:.38,'stroke-width':e.hot?1.9:1.15},layer)
 }
 for(let n of active){
  let [x,y]=xy.get(n.id),chosen=n===current,hot=chosen||current.links.has(n.id);
  let hub=n.kind==='Project'||n.name==='Brain',r=chosen?14:hub?10:Math.min(9,4+n.links.size*.58);
  let g=make('g',{'data-id':n.id,role:'button',tabindex:0,'aria-label':n.name,transform:'translate('+x+' '+y+')'},layer);
  make('title',{},g).textContent=n.name;
  make('circle',{r,fill:hot?'var(--accent)':hub?'var(--ink)':'var(--muted)',stroke:'var(--bg)','stroke-width':2},g);
  if(chosen)make('circle',{r:5,fill:'var(--bg)'},g);
  make('circle',{r:Math.max(r,hitSize),fill:'transparent'},g);
  g.onclick=()=>{if(!suppressClick)select(n)};g.onkeydown=e=>{if(['Enter',' '].includes(e.key)){e.preventDefault();select(n)}};
  if(hot||hub||near||active.length<12||zoom>1.67)labels.push({x,y,n,chosen,hub,hot});
 }
 const compact=window.matchMedia('(max-width:630px)').matches;
 let placed=[];
 for(let {x,y,n,chosen,hub,hot} of labels.sort((a,b)=>Number(b.chosen)-Number(a.chosen)||Number(b.hot)-Number(a.hot)||Number(b.hub)-Number(a.hub))){
  const limit=compact?14:23;
  const label=n.name.length>limit?n.name.slice(0,limit-1)+'…':n.name;
  const sz=compact?(chosen?35:hot?31:28):(chosen?21:hot?19:17),w=label.length*sz*.62+16;
  const lx=Math.max(w/2,Math.min(1000-w/2,x));
  let ly=[y+sz+(chosen?25:15),y-(chosen?32:21)].find(t=>t>sz+4&&t<640&&!placed.some(([a,b,c])=>Math.abs(a-lx)<(c+w)/2&&Math.abs(b-t)<sz+12));
  if(!ly)continue;placed.push([lx,ly,w]);
  const text=make('text',{x:lx,y:ly,'text-anchor':'middle',fill:chosen?'var(--bg)':hot||hub?'var(--ink)':'var(--muted)',
                         'font-size':sz,'font-weight':chosen?700:500},layer);
  text.textContent=label;text.dataset.id=n.id;text.onclick=()=>{if(!suppressClick)select(n)};
  if(chosen){
   text.setAttribute('class','selected');
   const width=text.getComputedTextLength()||w;
   const plate=make('rect',{x:lx-width/2-10,y:ly-sz-3,width:width+20,height:sz+12,rx:2,fill:'var(--accent)','pointer-events':'none'},layer);
   layer.insertBefore(plate,text);
  }
 }
}
$('local').onclick=()=>{near=true;reset();render()};$('global').onclick=()=>{near=false;reset();render()};
$('back').onclick=()=>{if(stack.length)select(stack.pop(),true)};
$('fit').onclick=()=>{reset();render()};
function scale(f){zoom=Math.min(4,Math.max(.6,zoom*f));render()}
$('in').onclick=()=>scale(1.2);$('out').onclick=()=>scale(1/1.2);

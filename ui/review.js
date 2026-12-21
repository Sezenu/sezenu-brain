$('folder').onchange=async e=>{
 const token=++openId;
 const files=Array.from(e.target.files).filter(f=>/\.md$/i.test(f.name)&&!f.webkitRelativePath.split('/').some(s=>s.startsWith('.')));
 e.target.value='';
 if(!files.length||files.length>5000||files.some(f=>f.size>4194304)||files.reduce((s,f)=>s+f.size,0)>67108864){($('start').hidden?$('message'):$('startNote')).textContent='Choose a smaller folder with 1–5,000 visible Markdown files, up to 4 MiB each and 64 MiB total.';return}
 try{
  const content=[];
  for(let i=0;i<files.length;i+=48){
   if(openId!==token)return;
   content.push(...await Promise.all(files.slice(i,i+48).map(async f=>[f.webkitRelativePath.split('/').slice(1).join('/'),await f.text()])))
  }
  if(openId!==token)return;
  $('message').textContent='';read(content,files[0].webkitRelativePath.split('/')[0],false)
 }catch{if(openId===token)$('message').textContent='Could not read this folder. Try a local copy.'}
};
const sampleWork=['Confirm the last ferry','Check the Sunday timetable','Print a map proof','Get museum opening hours','Approve the blue palette'].map((title,i)=>{
 const project=['Weekend Letter','Field Guide','Print Studio','Field Guide','Print Studio'][i];
 const id='00000000000'+i;
 return ['Projects/'+project+'/Task '+id+'.md','# '+title+'\n\nKind: task  \nCreated: 2026-06-0'+(i+1)+'T12:00:00Z  \nProject: [[Projects/'+project+'/'+project+']]\nTask ID: '+id+'\n\nStatus: '+['open','open','doing','waiting','open'][i]]
});
sampleWork.push(['Projects/Print Studio/Done 000000000004.md','# Palette approved\n\nKind: completion  \nCreated: 2026-06-06T10:00:00Z  \nTask ID: 000000000004']);
$('demo').onclick=()=>{openId++;$('message').textContent='';read([...example,...sampleWork],'Harbor',true)};

let view='Graph', lastTag='', refreshing=false;
const fieldValue=(n,key)=>key==='Created'?n.created:key==='Task ID'?n.taskId:n.raw.match(new RegExp('^'+key+': ([^\\r\\n]+)','m'))?.[1].trim()||'';
const dateOf=n=>Date.parse(fieldValue(n,'Created'))||0;
const contentNodes=()=>nodes.filter(n=>!['Project','completion'].includes(n.kind)&&n.path!=='Brain.md');
const taskKey=n=>JSON.stringify([n.path.slice(0,n.path.lastIndexOf('/')),fieldValue(n,'Task ID')]);
const terms=text=>new Set((text.toLowerCase().match(/[a-z0-9]+/g)||[]).filter(t=>t.length>1&&!/^(an|and|are|at|be|by|can|could|did|do|does|for|from|have|how|in|is|it|of|on|or|our|please|show|that|the|this|to|was|we|were|what|when|where|which|why|with|would|you|me|my|about|chosen|choose|chose|decide|decided)$/.test(t)));
function computeMemory(){
 const paths=new Map(nodes.map(n=>[n.path,n]));
 const completed=new Set(nodes.filter(n=>n.kind==='completion').map(taskKey));
 for(const n of nodes){
  n.done=n.kind==='task'&&!!fieldValue(n,'Task ID')&&completed.has(taskKey(n));
  const old=paths.get((n.raw.match(/\n\nSupersedes: \[\[([^\]\n]+)\]\]\r?\n/)||[])[1]+'.md');
  if(old&&old!==n&&old.kind==='decision'&&n.kind==='decision'&&n.project===old.project&&dateOf(old)<=dateOf(n))old.replaced=true;
  n.words=terms(n.name+' '+n.body.slice(0,6000));
 }
}
function column(title,entries,caption){
 const lane=document.createElement('div'),heading=document.createElement('h3');
 lane.className='lane';heading.textContent=title+'  /  '+entries.length;
 lane.append(heading);$('columns').append(lane);
 if(!entries.length){let msg=document.createElement('small');msg.textContent='No entries';lane.append(msg)}
 for(const n of entries){
  const btn=button(n.name,()=>{reset();select(n);$('name').scrollIntoView({block:'nearest'})});
  const details=document.createElement('small');details.textContent=caption(n);
  btn.prepend(details);lane.append(btn);
 }
}
function review(){
 $('columns').replaceChildren();
 const noteList=contentNodes().sort((a,b)=>dateOf(b)-dateOf(a));
 const list=noteList.filter(n=>!n.replaced), label=n=>n.project+'  /  '+(fieldValue(n,'Created').slice(0,10)||n.kind);
 const chosen=$('report').value;
 $('hint').textContent='';
 if(chosen==='gaps'){
  $('hint').textContent='Missing or ambiguous links and empty notes. Open the source to decide what to add.';
  column('Unresolved references',list.filter(n=>n.missing.length),n=>label(n)+' · '+n.missing.slice(0,5).join(', '));
  column('Empty notes',list.filter(n=>!n.body),label);
 }else if(chosen==='health'){
  $('hint').textContent='Review flags are suggestions. A shared title alone cannot establish a contradiction.';
  const decisions=list.filter(n=>n.kind==='decision');
  column('Check decisions',decisions.filter(n=>decisions.some(o=>n!==o&&o.project===n.project&&o.name.toLowerCase()===n.name.toLowerCase()&&o.body!==n.body)),label);
  column('No content links',list.filter(n=>['decision','note'].includes(n.kind)&&![...n.links].some(i=>nodes[i].kind!=='Project'&&nodes[i].path!=='Brain.md')),label);
  column('Over 90 days',decisions.filter(n=>dateOf(n)&&Date.now()-dateOf(n)>90*86400000),label);
 }else if(chosen==='timeline'){
  column('Decision timeline',noteList.filter(n=>n.kind==='decision'),n=>(n.replaced?'Superseded':'Current')+' / '+label(n)+' · '+n.body.slice(0,110));
 }else if(chosen==='activity'){
  column('Recorded handoffs',noteList.filter(n=>n.kind==='handoff'),n=>(fieldValue(n,'Agent')||'Unattributed')+' / '+label(n)+' · '+n.body.slice(0,100));
 }else if(chosen==='weekly'){
  const recent=nodes.filter(n=>dateOf(n)&&Date.now()-dateOf(n)>=0&&Date.now()-dateOf(n)<7*86400000).sort((a,b)=>dateOf(b)-dateOf(a));
  column('Decisions',recent.filter(n=>n.kind==='decision'),label);
  column('Completed',recent.filter(n=>n.kind==='completion'),n=>label(n)+' · '+n.body.slice(-80));
  column('Handoffs',recent.filter(n=>n.kind==='handoff'),label);
 }else{
  column('Next tasks',list.filter(n=>n.kind==='task'&&!n.done),label);
  column('Latest decisions',list.filter(n=>n.kind==='decision').slice(0,5),label);
  column('Resume work',list.filter(n=>n.kind==='handoff').slice(0,5),n=>label(n)+' · '+n.body.slice(0,100));
 }
}
function ask(){
 $('columns').replaceChildren();
 const query=terms($('question').value.trim()),project=$('scope').value;
 $('hint').textContent='';
 if(!query.size){if($('question').value.trim())$('hint').textContent='Add a specific topic or project keyword.';return;}
 const hits=contentNodes().filter(n=>!n.replaced&&(!project||n.project===project)).map(n=>{
  const matched=[...query].filter(w=>n.words.has(w));
  return {n,score:matched.length,matched};
 }).filter(h=>h.score>=Math.min(2,query.size)&&h.score*2>=query.size).sort((a,b)=>b.score-a.score||dateOf(b.n)-dateOf(a.n));
 if(!hits.length){
  $('hint').textContent='No matching source. Try another project or keyword.';
  return;
 }
 column('Source matches',hits.slice(0,5).map(h=>h.n),n=>{
  const idx=Math.max(0,n.body.toLowerCase().search(new RegExp([...query].join('|')))-45);
  return n.path+'   /   '+(idx?'…':'')+n.body.slice(idx,idx+245);
 });
}
function suggest(){
 const dest=$('suggestions');dest.replaceChildren();
 const similar=contentNodes().filter(n=>n!==current&&!n.replaced&&n.project===current.project&&!current.links.has(n.id))
 .map(n=>({n,count:[...current.words].filter(w=>n.words.has(w)).length})).filter(h=>h.count>=2).sort((a,b)=>b.count-a.count).slice(0,3);
 $('similar').hidden=!similar.length;
 for(const {n,count} of similar)dest.append(noteLink(n,n.name+' · '+count+' shared terms'));
}
$('report').onchange=review;
$('askForm').onsubmit=e=>{e.preventDefault();if($('method').value==='keyword')ask();else modelAsk()};
$('scope').onchange=ask;
$('try').onclick=()=>$('demo').click();
$('choose').onclick=()=>$('folder').click();
function loaded(){
 document.body.classList.add('ready');
 $('start').hidden=true;$('views').hidden=false;$('searchOpen').hidden=false;
 if(!liveMode||!lastTag)resetHistory();
 $('question').value='';$('scope').replaceChildren(new Option('All projects',''));
 for(const p of new Set(nodes.map(n=>n.project)))$('scope').append(new Option(p,p));
 $('sourceTag').textContent=liveMode?'Personal · Live':exampleMode?'Sample · Harbor':'Local · Snapshot';
 $('newEntry').hidden=!features.editable;
 $('status').textContent=features.editable?'Editing enabled · '+features.editable:liveMode?'Read-only · Updated from this computer':'Read-only · Files stay in this tab';
 computeMemory();
}
async function refresh(){
 if(refreshing||document.hidden||choices.isOpen()||document.querySelector('dialog[open]')||playing||moving)return;
 refreshing=true;
 try{
  const res=await fetch('notes',{cache:'no-store',headers:lastTag?{'If-None-Match':lastTag}:{}});
  if(res.status===304){$('sourceTag').textContent='Personal · Live';return}
  if(!res.ok)throw Error();
  const files=await res.json();
  if(choices.isOpen()||document.querySelector('dialog[open]')||moving||playing)return;
  if(!files.length)throw Error();
  const prev=current?.path,oldView=view,jump=$('legend').value,scope=$('scope').value,question=$('question').value,query=$('q').value;
  const oldNear=near,oldZoom=zoom,oldPan=pan,position=document.querySelector('aside').scrollTop;
  read(files,'My brain',false);
  current=nodes.find(n=>n.path===prev)||current;
  $('legend').value=current.path===prev&&groups.includes(jump)?jump:'';
  choices.sync($('legend'));
  near=oldNear;zoom=oldZoom;pan=oldPan;
  $('question').value=question;$('scope').value=scope;choices.sync($('scope'));
  if(scope&&$('scope').value!==scope)$('question').value='';
  changeView(oldView);if(oldView==='Graph')render();
  document.querySelector('aside').scrollTop=position;
  if(query)$('q').value=query;
  lastTag=res.headers.get('ETag');
 }catch{
  $('sourceTag').textContent='Refresh stopped · Check the local server';
  $('startNote').textContent='Could not load your notebook. Check the local server and the vault size.';
 }finally{refreshing=false}
}

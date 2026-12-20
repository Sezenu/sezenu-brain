
let playing,editorTag='',replayData=[],activePage='home';
const byTime=(a,b)=>dateOf(a)-dateOf(b)||a.path.localeCompare(b.path);
const area=$('studioArea');
function textElement(tag,text,parent=area){
 const el=document.createElement(tag);el.textContent=text;parent.append(el);return el;
}
function openPage(page){
 stopReplay();
 activePage=page;

 changeView('Studio');
}
function reviewPage(page){
 $('report').value=page;choices.sync($('report'));changeView('Review')
}
function browse(n){select(n);$('name').scrollIntoView({block:'nearest'})}
function listNote(n,caption,parent=area){
 const card=button(n.name,()=>browse(n));card.className='entry';attachPeek(card,n);
 textElement('small',caption,card);parent.append(card);
}
function studio(){
 if(area.contains($('themeBox')))document.body.append($('themeBox'));
 area.replaceChildren();
 $('boardTitle').textContent=pageLabel(activePage);
 if(['favorites','recent'].includes(activePage)){historyView();return}
 const all=contentNodes().sort((a,b)=>dateOf(b)-dateOf(a)),active=all.filter(n=>!n.replaced);
 const tasks=all.filter(n=>n.kind==='task'&&!n.done);
 const summary=n=>n.project+' / '+(fieldValue(n,'Created').slice(0,10)||'Undated');
 const actions=()=>{const el=document.createElement('div');el.className='bar';area.append(el);return el};
 if(activePage==='replay'){startReplay();return}
 if(activePage==='home'){
  const bar=actions();
  bar.append(button('Morning brief',()=>reviewPage('brief')),button('Weekly review',()=>reviewPage('weekly')),button('Replay →',()=>openPage('replay')));
  if(features.editable)bar.append(button('+ New task',()=>editForm('task')));
  for(const [label,list] of [['Next up',tasks],['Latest decisions',active.filter(n=>n.kind==='decision')],['Handoffs',active.filter(n=>n.kind==='handoff')]]){
   textElement('h3',label+' / '+list.length);
   if(!list.length)textElement('small','Nothing recorded yet.');
   list.slice(0,4).forEach(n=>listNote(n,summary(n)));
  }
 }else if(activePage==='projects'){
  for(const name of [...new Set(all.map(n=>n.project))].sort()){
   const entries=all.filter(n=>n.project===name);
   textElement('h3',name+' / '+entries.length+' entries · '+tasks.filter(n=>n.project===name).length+' open tasks');
   entries.slice(0,4).forEach(n=>listNote(n,summary(n)));
   actions().append(button('Ask this project',()=>{$('scope').value=name;choices.sync($('scope'));$('question').value='';changeView('Ask');$('question').focus()}))
  }
 }else if(activePage==='inbox'||activePage==='people'){
  const inbox=activePage==='inbox';
  textElement('p',inbox?'Sources saved for review. For files, transcripts and OCR use the collect command.':'People notes are visible project notes titled “Person - Name”. Private profile entries stay outside this viewer.');
  const list=active.filter(n=>n.name.startsWith(inbox?'Inbox - ':'Person - '));
  if(features.editable)actions().append(button(inbox?'+ Save text or link':'+ Person note',()=>editForm(inbox?'inbox':'person')));
  else textElement('small','To add entries, launch the installed dashboard with --edit-project and a project name.');
  if(!list.length)textElement('h3','No entries yet');
  list.forEach(n=>listNote(n,summary(n)+' · '+n.body.slice(0,130)));
 }else if(activePage==='insights'){
  const bar=actions();bar.append(button('Memory health',()=>reviewPage('health')),button('Knowledge gaps',()=>reviewPage('gaps')));
  textElement('h3','Most connected notes');
  active.slice().sort((a,b)=>b.links.size-a.links.size).slice(0,5).forEach(n=>listNote(n,n.links.size+' links · '+summary(n)));
  const groups=new Map();
  for(const n of active){
   const key=n.body.toLowerCase().replace(/\s+/g,' ').trim();
   if(key.length<4)continue;
   if(!groups.has(key))groups.set(key,[]);groups.get(key).push(n)
  }
  const copies=[...groups.values()].filter(group=>group.length>1);
  textElement('h3','Repeated text / '+copies.length+' groups');
  copies.slice(0,10).forEach(group=>group.forEach(n=>listNote(n,n.path)));
  if(liveMode&&current.path.startsWith('Projects/')){
   textElement('h3','Explore from “'+current.name+'”');
   const calls=actions(),result=document.createElement('div');area.append(result);
   for(const cmd of ['smart-links','serendipity','duplicates']){
    calls.append(button(cmd,async()=>{
     result.textContent='Looking in '+current.project+'…';
     try{
      const data=await api({action:cmd,query:current.path,project:current.project});
      result.replaceChildren();textElement('small',data.mode+' · '+data.results.length+' results',result);
      for(const row of data.results){
       const n=nodes.find(n=>n.path===row.source);
       if(n)listNote(n,row.reason+(row.other?' / '+row.other:''),result);
      }
     }catch(error){result.textContent=error.message}
    }))
   }
  }
 }else if(activePage==='settings'){
  area.append(themeBox);
  textElement('h3','Session');
  textElement('p',$('sourceTag').textContent+' · '+(features.editable?'Editable project: '+features.editable:'Read-only'));
  textElement('p','Search: '+(features.encoder?'Hybrid / local model':'Keyword')+' · Chat: '+(features.chat?'Local Ollama enabled':'Off'));
  textElement('p','Only the theme is stored in this browser. Restart the dashboard to change models or editing permissions.');
  textElement('h3','Private controls');
  textElement('p','Check sharing with python brain.py profile show on a private screen.');
  if(features.editable){
   const name=features.editable;
   if(features.sessionReview)sessionReview(name);
   textElement('p','Recall mode for '+name+' · Balanced is the default. Economy skips prompt search. Thorough requests every eligible English lookup. Manual turns hooks off.');
   const bar=actions();
   bar.classList.add('recallModes');
   const selectMode=()=>{for(const item of bar.children)item.setAttribute('aria-pressed',String(item.dataset.mode===features.mode))};
   for(const level of ['economy','balanced','thorough','manual']){
    const item=button(level[0].toUpperCase()+level.slice(1),async()=>{
     try{
      const data=await api({action:'mode',project:name,level},lastTag);
      features.mode=level;selectMode();$('notice').textContent=data.result
     }catch(error){$('notice').textContent=error.message}
    });
    item.dataset.mode=level;bar.append(item)
   }
   selectMode();
   continuityPanel(name);
   textElement('h3','Memory Inspector');
   const panel=textElement('div','');panel.className='memoryInspector';
   panel.setAttribute('aria-live','polite');
   async function inspectRecall(){
    try{
     const {records}=await api({action:'inspector',project:name},lastTag);
     panel.replaceChildren();
     if(!records.length){panel.textContent='No recall history for this project yet.';return}
     records.forEach((r,index)=>{
      const card=document.createElement('details');card.open=index===0;
      const summary=document.createElement('summary');
      const when=new Date(r.issued*1000).toLocaleString();
      summary.textContent=[r.mode,r.status,when].filter(Boolean).join(' · ');
      card.append(summary);
      const list=document.createElement('dl');
      const values=[['Client',r.client],['Original matches',r.original],['Local rewrites',r.translated],['Vector matches',r.semantic],['English matches',r.hits],
       ['Duplicates skipped',r.duplicates],['Over budget',r.dropped],['Possible conflicts',r.conflicts],
       ['Linked candidates',r.related],['Notes emitted',r.delivered],
       ['Context bytes',r.budget ? r.bytes+' / '+r.budget : null],
       ['Estimated tokens',r.budget ? '~'+Math.ceil(r.bytes/3) : null],
       ['Pattern check',r.verified?'Passed':'Unchecked']];
      for(const [label,value] of values){
       if(value==null)continue;
       const term=document.createElement('dt'),count=document.createElement('dd');
       term.textContent=label;count.textContent=value;list.append(term,count)
      }
      card.append(list);panel.append(card)
     })
    }catch(error){panel.textContent=error.message}
   }
   actions().append(button('Refresh history',inspectRecall));
   textElement('p','Search execution and output only. A match does not confirm the answer. Estimates use three bytes per token.');
   inspectRecall()
  }
 }
}
function stopReplay(){clearInterval(playing);playing=null}
function startReplay(){
 replayData=nodes.slice().sort(byTime);
 textElement('p','Creation dates only · Undated notes first.');
 const bar=textElement('div','');bar.className='bar';
 const play=button('Play',()=>{if(playing){stopReplay();play.textContent='Play';return}
  if(+slider.value>=replayData.length)slider.value=1;
  play.textContent='Pause';playing=setInterval(()=>{slider.value=+slider.value+1;draw();if(+slider.value>=replayData.length){stopReplay();play.textContent='Replay'}},Math.max(70,Math.min(620,11000/replayData.length)))});
 const slider=document.createElement('input');slider.type='range';slider.min=1;slider.max=replayData.length;slider.value=replayData.length;slider.setAttribute('aria-label','Recorded notes');slider.style.flex='1';
 bar.append(play,slider,button('Export animated SVG',()=>saveReplay()));
 const stamp=textElement('small','');
 const canvas=document.createElementNS('http://www.w3.org/2000/svg','svg');
 canvas.setAttribute('viewBox','0 0 1000 650');canvas.id='replayGraph';area.append(canvas);
 const focus=button('',()=>browse(replayData[+slider.value-1]));area.append(focus);
 function draw(){
  const count=+slider.value,items=replayData.slice(0,count),last=items[count-1];
  stamp.textContent=count+' / '+replayData.length+' notes   ·   '+(dateOf(last)?new Date(dateOf(last)).toLocaleString():'Undated');
  focus.textContent=last.name+'  →  '+last.path;canvas.replaceChildren();
  const ids=new Set(items.map(n=>n.id));let budget=4000;
  for(const n of items)for(const id of n.links)if(id<n.id&&ids.has(id)&&budget-->0){
   const o=nodes[id];make('line',{x1:n.x,y1:n.y,x2:o.x,y2:o.y,stroke:n===last||o===last?'var(--accent)':'var(--muted)',opacity:.55},canvas)
  }
  for(const n of items)make('circle',{cx:n.x,cy:n.y,r:n===last?13:Math.min(9,3+n.links.size*.6),fill:n===last?'var(--accent)':'var(--ink)'},canvas)
 }
 slider.oninput=draw;draw()
}
function saveReplay(){
 const style=getComputedStyle(document.documentElement);
 const color=k=>style.getPropertyValue(k).trim();
 const out=document.createElementNS('http://www.w3.org/2000/svg','svg');
 out.setAttribute('viewBox','0 0 1000 710');
 make('rect',{width:1000,height:710,fill:color('--bg')},out);
 const order=new Map(replayData.map((n,i)=>[n.id,i]));
 const when=new Map(replayData.map((n,i)=>[n.id,(10*i/replayData.length).toFixed(2)+'s']));
 let budget=4000;
 for(const n of replayData){
  const g=make('g',{opacity:0},out);
  make('animate',{attributeName:'opacity',from:0,to:1,begin:when.get(n.id),dur:'.3s',fill:'freeze'},g);
  for(const id of n.links)if(order.get(id)<order.get(n.id)&&budget-->0){
   const other=nodes[id];make('line',{x1:n.x,y1:n.y,x2:other.x,y2:other.y,stroke:color('--muted'),opacity:.48},g)
  }
  make('circle',{cx:n.x,cy:n.y,r:5,fill:color('--accent')},g);
 }
 make('text',{x:40,y:685,'font-family':'sans-serif','font-size':22,fill:color('--ink')},out).textContent='Sezenu Brain  /  '+replayData.length+' notes';
 const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([new XMLSerializer().serializeToString(out)],{type:'image/svg+xml'}));a.download='brain-replay.svg';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000)
}
async function api(payload,tag){
 const response=await fetch('action',{method:'POST',headers:{'Content-Type':'application/json','X-Sezenu':'local',...(tag?{'If-Match':tag}:{})},body:JSON.stringify(payload)});
 if(response.status===409)throw Error('The notebook changed. Close the form and reopen it before saving.');
 if(!response.headers.get('content-type')?.includes('application/json'))throw Error('Check your dashboard permissions.');
 const data=await response.json();if(!response.ok)throw Error(data.error);return data;
}
function editForm(action,n){
 if(playing){stopReplay();studio()}
 editorTag=lastTag;
 $('draftAction').value=action;$('draftAction').disabled=action==='edit';
 $('draftTitle').value=n?n.name:'';$('draftTitle').disabled=!!n;
 $('draftBody').value=n?n.raw.replace(/\r/g,'').split('\n\n').slice(2).join('\n\n').trim():'';
 $('draftSource').value=n?n.path:'';$('draftError').textContent='';
 $('draftProject').textContent=features.editable;choices.sync($('draftAction'));$('editor').showModal()
}
$('draftCancel').onclick=()=>$('editor').close();
$('draft').onsubmit=async event=>{
 event.preventDefault();
 const action=$('draftAction').value;
 const payload={project:features.editable,action:action==='person'?'note':action,title:(action==='person'?'Person - ':'')+$('draftTitle').value,body:$('draftBody').value,source:$('draftSource').value};
 $('draftSave').disabled=true;
 try{const data=await api(payload,editorTag);$('editor').close();$('notice').textContent=data.result;await refresh()}
 catch(error){$('draftError').textContent=error.message}finally{$('draftSave').disabled=false}
};

$('newEntry').onclick=()=>editForm('note');
$('editNote').onclick=()=>editForm('edit',current);
function taskSelect(n){
 const select=document.createElement('select');select.setAttribute('aria-label','Move '+n.name);
 for(const [v,l] of [['open','Open'],['doing','In progress'],['waiting','Waiting'],['done','Mark done']])select.append(new Option(l,v));
 const initial=n.body.match(/^Status: (doing|waiting)/)?.[1]||'open';select.value=initial;
 select.onchange=async()=>{
  const expected=lastTag;
  if(select.value==='done'&&!await confirmAction('Complete task?',n.name,'Mark done')){
   select.value=initial;choices.sync(select);return
  }
  select.disabled=true;
  try{await api({project:n.project,action:select.value,id:fieldValue(n,'Task ID')},expected);$('notice').textContent='Task updated · '+n.name;await refresh()}
  catch(error){select.value=initial;$('notice').textContent=error.message}finally{select.disabled=false}
 };return select
}
async function modelAsk(){
 const query=$('question').value.trim(),project=$('scope').value;
 if(!query||!project){$('hint').textContent='Choose a single project and enter a question.';return}
 const dest=$('columns');dest.replaceChildren();$('hint').textContent='Searching '+project+'…';
 const snapshot=openId;
 try{
  const data=await api({action:$('method').value,query,project});
  if(snapshot!==openId||view!=='Ask'||$('question').value.trim()!==query||$('scope').value!==project)return;
  $('hint').textContent=data.answer||data.mode;
  const rows=data.sources||data.results||[];
  if(!rows.length&&!data.answer)$('hint').textContent='No matching sources.';
  for(const row of rows){const n=nodes.find(n=>n.path===row.source);if(n)listNote(n,row.source+' · '+row.excerpt,dest)}
 }catch(error){$('hint').textContent=error.message}
}

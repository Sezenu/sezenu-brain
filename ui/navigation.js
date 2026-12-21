const mobile=matchMedia('(max-width:900px)'),themeBox=$('themeBox');
const sideButtons=[...document.querySelectorAll('#views [aria-pressed],#views [data-page]')];
const keysFor=value=>/Mac|iPhone|iPad/.test(navigator.platform)?value.replaceAll('Ctrl','⌘'):value;
$('searchOpen').querySelector('kbd').textContent=keysFor('Ctrl K');
for(const [name,key] of Object.entries({'Search and commands':'Ctrl K','Find a note':'Ctrl P or /','Find in note':'Ctrl F','Toggle sidebar':'Ctrl B','Focus note':'Shift F','Bookmark':'Shift S','Home':'G H','Graph':'G G','Tasks':'G T','Bookmarks':'G B','New note · editing enabled':'Ctrl N or Alt N','Save entry':'Ctrl Enter','Shortcuts':'?','Close':'Esc'})){
 const row=textElement('div','',$('keyList'));
 textElement('span',name,row);textElement('kbd',keysFor(key),row)
}
textElement('small','If the browser reserves a shortcut, use the sidebar or / instead.',$('keyList'));
function icon(name){
 const el=make('svg',{class:'ico','aria-hidden':'true'},document.createDocumentFragment());
 make('use',{href:'#i-'+name},el);return el
}
function pageLabel(id){return sideButtons.find(b=>b.dataset.page===id)?.getAttribute('aria-label')||id}
function hideDrawer(){
 document.body.classList.remove('drawer');$('shade').hidden=true;
 $('toggle').setAttribute('aria-expanded',String(!mobile.matches&&!document.body.classList.contains('compact')))
}
function toggleSide(){
 if(mobile.matches){
  if(document.body.classList.contains('drawer'))return hideDrawer();
  document.body.classList.add('drawer');$('shade').hidden=false;$('toggle').setAttribute('aria-expanded','true');
  $('views').querySelector('button:not([hidden])').focus()
 }else{document.body.classList.toggle('compact');
  for(const b of $('views').querySelectorAll('button')){
   if(document.body.classList.contains('compact'))b.title=b.getAttribute('aria-label');else b.removeAttribute('title')
  }
  hideDrawer();if(view==='Graph')drawGraph()}
}
mobile.addEventListener('change',hideDrawer);$('toggle').onclick=toggleSide;$('shade').onclick=hideDrawer;
function setFocus(on){
 document.body.classList.toggle('focused',on);
 $('focus').replaceChildren(icon(on?'minimize-2':'maximize-2'));
 $('focus').title=on?'Exit focus (Esc)':'Focus mode (Shift F)';
 $('focus').setAttribute('aria-label',on?'Exit focus':'Focus mode');
 $('focus').setAttribute('aria-pressed',String(on));hideDrawer()
}
$('focus').onclick=()=>setFocus(!document.body.classList.contains('focused'));
function updateNavigation(){
 hideDrawer();$('vaultMenu').hidden=true;$('peek').hidden=true;
 if(view!=='Graph'){if(document.body.classList.contains('focused'))setFocus(false);$('noteFind').hidden=true}
 for(const b of sideButtons)b.setAttribute('aria-pressed',String(b.dataset.page?view==='Studio'&&b.dataset.page===activePage:b.id==='view'+view))
}
for(const b of sideButtons){
 b.removeAttribute('title');
 if(b.dataset.page)b.onclick=()=>openPage(b.dataset.page);
 const action=b.onclick;
 b.onclick=()=>{action();window.scrollTo(0,0)}
}
$('vaultSwitch').onclick=()=>{if(!liveMode)$('vaultMenu').hidden=!$('vaultMenu').hidden};
document.addEventListener('click',e=>{if(!e.target.closest('#vaultSwitch'))$('vaultMenu').hidden=true});
$('help').onclick=()=>{hideDrawer();$('hotkeys').showModal()};
$('legend').onchange=()=>{
 const p=$('legend').value;
 reset();
 if(!p){
  near=false;
  const hub=nodes.find(n=>n.path==='Brain.md');
  if(hub)select(hub);else render();
  return
 }
 const n=nodes.find(n=>n.project===p&&n.kind==='Project')||nodes.find(n=>n.project===p);
 if(n)select(n)
};
function renderTrail(){
 const dest=$('trail');dest.replaceChildren();
 const name=current.project,project=nodes.find(n=>n.kind==='Project'&&n.project===name);
 dest.append(button('Projects',()=>openPage('projects')),icon('chevron-right'),button(name,()=>project&&project!==current?select(project):openPage('projects')));
 dest.lastChild.title=name
}
let bookmarks=new Set(),recent=[],lastNote,quickNote,peekTimer;
function resetHistory(){
 recent=[];bookmarks=new Set();lastNote=null;quickNote=null;
 $('peek').hidden=true;$('noteFind').hidden=true;
 $('notice').textContent='';$('quickBody').textContent='';$('quickTitle').textContent=''
}
function historyView(){
 const pinned=activePage==='favorites';
 const entries=(pinned?[...bookmarks]:recent).map(path=>nodes.find(n=>n.path===path)).filter(Boolean);
 textElement('small',pinned?'Bookmarks stay in this tab for the current vault.':'Last 20 notes opened in this session.');
 if(!entries.length)textElement('p',pinned?'Use the bookmark icon on a note to keep it here.':'Open a note to get started.');
 for(const n of entries)listNote(n,n.path)
}
function updateStar(){
 const saved=bookmarks.has(current.path);
 $('star').setAttribute('aria-pressed',String(saved));
 $('star').title=saved?'Remove bookmark (Shift S)':'Bookmark note (Shift S)';
 $('star').setAttribute('aria-label',saved?'Remove bookmark':'Bookmark note')
}
$('star').onclick=()=>{
 if(!bookmarks.delete(current.path))bookmarks.add(current.path);
 updateStar()
};
function noteChanged(){
 if(current.path!==lastNote){
  $('inside').value='';$('noteFind').hidden=true;$('peek').hidden=true;
  $('story').parentElement.open=false;
  recent=[current.path,...recent.filter(s=>s!==current.path)].slice(0,20);lastNote=current.path
 }
 updateStar();highlight()
}
function highlight(){
 const text=displayBody(current)||'No text in this note.',q=$('inside').value.trim();
 const box=$('body');box.replaceChildren();$('matches').textContent='';
 if(!q||$('noteFind').hidden){box.textContent=text;return}
 let from=0,count=0;
 const regex=new RegExp(q.replace(/[.*+?^$(){}|[\]\\]/g,'\\$&'),'gi');
 for(const hit of text.matchAll(regex)){
  box.append(text.slice(from,hit.index));textElement('mark',hit[0],box);
  from=hit.index+hit[0].length;
  if(++count===500)break
 }
 box.append(text.slice(from));$('matches').textContent=count===500?'500+':String(count)
}
$('inside').oninput=highlight;
$('endFind').onclick=()=>{$('noteFind').hidden=true;highlight()};
function findNote(){
 if(view!=='Graph')$('viewGraph').click();
 $('noteFind').hidden=false;$('inside').focus();$('inside').select();highlight()
}
function attachPeek(btn,n){

 btn.onmouseenter=()=>{
  clearTimeout(peekTimer);
  if(!matchMedia('(hover:hover)').matches)return;
  peekTimer=setTimeout(()=>{
   if(!btn.matches(':hover')||!nodes.includes(n))return;
   const panel=$('peek'),rect=btn.getBoundingClientRect();
   panel.replaceChildren();textElement('small',n.project,panel);textElement('strong',n.name,panel);
   textElement('p',displayBody(n).slice(0,220),panel);panel.hidden=false;
   panel.style.left=Math.max(8,Math.min(innerWidth-panel.offsetWidth-8,rect.left))+'px';
   panel.style.top=(rect.top>panel.offsetHeight+14?rect.top-panel.offsetHeight-8:rect.bottom+6)+'px'
  },370)
 };
 btn.onmouseleave=()=>{clearTimeout(peekTimer);$('peek').hidden=true}
}
function noteLink(n,label=n.name){
 const row=document.createElement('div');row.className='linkRow';
 const link=button(label,()=>select(n));attachPeek(link,n);
 const preview=button('',()=>{
  quickNote=n;$('quickTitle').textContent=n.name;$('quickBody').textContent=displayBody(n).slice(0,2000);
  $('quick').showModal()
 });
 preview.title='Quick peek';preview.setAttribute('aria-label','Preview '+n.name);preview.append(icon('eye'));
 row.append(link,preview);return row
}
$('jump').onclick=()=>{$('quick').close();select(quickNote)};
for(const d of document.querySelectorAll('dialog')){
 d.querySelector('[data-close]')?.addEventListener('click',()=>d.close());
 d.addEventListener('click',e=>{
  const r=d.getBoundingClientRect();
  if(e.target===d&&(e.clientX<r.left||e.clientX>r.right||e.clientY<r.top||e.clientY>r.bottom)&&d.id!=='editor')d.close()
 })
}
let onlyNotes=false,picked=0;
function palette(notesOnly=false){
 hideDrawer();onlyNotes=notesOnly;$('q').value='';
 $('q').placeholder=notesOnly?'Find a note':'Find a note or run a command';
 $('palette').showModal();lookup();$('q').focus()
}
$('searchOpen').onclick=()=>palette();
function lookup(){
 const query=$('q').value.toLowerCase().trim(),words=query.split(/\s+/).filter(Boolean);
 const box=$('results');box.replaceChildren();picked=0;
 function option(name,info,run,symbol){
  const b=button('',()=>{$('palette').close();run()});
  b.append(icon(symbol));const t=textElement('span',name,b);
  if(info)textElement('small',info,t);box.append(b)
 }
 const hits=nodes.map(n=>[n,words.reduce((s,w)=>s+(n.name.toLowerCase().includes(w)?4:n.raw.toLowerCase().includes(w)?1:0),0)])
  .filter(x=>x[1]||!words.length).sort((a,b)=>b[1]-a[1]);
 const actions=sideButtons.map(b=>[b.getAttribute('aria-label'),()=>b.click()]);
 actions.push(['Toggle sidebar',toggleSide],['Find in note',findNote],['Shortcuts',()=>$('help').click()],
  ['Focus note',()=>{if(view!=='Graph')$('viewGraph').click();setFocus(true)}]);
 if(features.editable)actions.unshift(['New note',()=>editForm('note')],['New task',()=>editForm('task')]);
 const commands=onlyNotes?[]:actions.filter(([name])=>words.every(w=>name.toLowerCase().includes(w)));
 const showCommands=()=>commands.forEach(([name,run])=>option(name,'',run,'command'));
 const insert=n=>option(n.name,n.path,()=>{reset();browse(n)},'file-text');
 if(!query&&!onlyNotes){
  recent.slice(0,4).forEach(p=>{const n=nodes.find(n=>n.path===p);if(n)insert(n)});
  showCommands()
 }else{
  if(commands.length&&query)showCommands();
  hits.forEach(([n])=>insert(n))
 }
 $('resultCount').textContent=!box.childElementCount?'No matches':!query&&!onlyNotes?'Recent notes and commands':
   hits.length+' notes'+(commands.length?' · '+commands.length+' commands':'');
 box.scrollTop=0;box.firstChild?.setAttribute('aria-selected','true')
}
$('q').oninput=lookup;
$('q').onkeydown=e=>{
 const options=$('results').children;
 if(!options.length)return;
 if(e.key==='Enter'){e.preventDefault();options[picked]?.click()}
 if(e.key==='ArrowDown'||e.key==='ArrowUp'){
  e.preventDefault();options[picked]?.removeAttribute('aria-selected');
  picked=(picked+(e.key==='ArrowUp'?-1:1)+options.length)%options.length;
  options[picked].setAttribute('aria-selected','true');options[picked].scrollIntoView({block:'nearest'})
 }
};
let chord=0;
document.addEventListener('keydown',e=>{
 if(e.isComposing||e.defaultPrevented||e.repeat)return;
 const key=e.key.toLowerCase(),mod=e.metaKey||e.ctrlKey;
 if($('editor').open&&!choices.isOpen()&&mod&&key==='enter'){e.preventDefault();if(!$('draftSave').disabled)$('draft').requestSubmit();return}
 if(document.querySelector('dialog[open]'))return;
 if(key==='escape'){
  if(!$('noteFind').hidden)$('endFind').click();
  else if(document.body.classList.contains('drawer'))hideDrawer();
  else if(!$('vaultMenu').hidden)$('vaultMenu').hidden=true;
  else setFocus(false);
  return
 }
 if(!current||e.target.closest('input,textarea,select,[contenteditable=true]'))return;
 let fn;
 if(mod||e.altKey){
  if(mod)fn=({k:()=>palette(),p:()=>palette(true),b:toggleSide,f:findNote})[key];
  if(key==='n'&&features.editable)fn=()=>editForm('note')
 }else if(key==='/')fn=()=>palette(true);
 else if(key==='?')fn=()=>$('help').click();
 else if(e.shiftKey&&view==='Graph'&&key==='f')fn=()=>$('focus').click();
 else if(e.shiftKey&&view==='Graph'&&key==='s')fn=()=>$('star').click();
 else if(performance.now()<chord){
  chord=0;fn=({h:()=>openPage('home'),g:()=>$('viewGraph').click(),t:()=>$('viewWork').click(),b:()=>openPage('favorites')})[key]
 }else if(key==='g')chord=performance.now()+900;
 if(fn){e.preventDefault();fn()}
});

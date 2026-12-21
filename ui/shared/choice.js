// Keep the select as the form's value and option source, not the displayed menu.
// This adapter owns the listbox, keyboard state and viewport placement only.
const choices=(()=>{
 const controls=new WeakMap();
 let active=null,serial=0;
 const visible=select=>Array.from(select.options).filter(o=>!o.hidden&&!o.disabled);
 function close(){
  if(!active)return;
  const {trigger,list}=active;
  trigger.setAttribute('aria-expanded','false');
  trigger.removeAttribute('aria-activedescendant');
  trigger.removeAttribute('aria-controls');
  list.remove();active=null
 }
 function position(){
  if(!active)return;
  const {trigger,list}=active,rect=trigger.getBoundingClientRect(),pad=10;
  if(!trigger.isConnected||!rect.width){close();return}
  const below=innerHeight-rect.bottom-pad-5,above=rect.top-pad-5;
  const width=Math.min(innerWidth-2*pad,Math.max(rect.width,205,Math.min(380,list.scrollWidth+18)));
  list.style.width=width+'px';
  const up=below<Math.min(list.scrollHeight,240)&&above>below;
  list.style.maxHeight=Math.max(48,Math.min(340,up?above:below))+'px';
  list.style.left=Math.max(pad,Math.min(innerWidth-width-pad,rect.left))+'px';
  list.style.top=Math.max(pad,up?rect.top-list.offsetHeight-5:rect.bottom+5)+'px'
 }
 function point(index,scroll=true){
  const {list,trigger,items}=active;
  const i=(index+items.length)%items.length;
  list.children[active.index]?.classList.remove('pointed');
  active.index=i;
  const row=list.children[i];row.classList.add('pointed');
  trigger.setAttribute('aria-activedescendant',row.id);
  if(scroll){
   if(row.offsetTop<list.scrollTop)list.scrollTop=row.offsetTop;
   if(row.offsetTop+row.offsetHeight>list.scrollTop+list.clientHeight)
    list.scrollTop=row.offsetTop+row.offsetHeight-list.clientHeight
  }
 }
 function commit(index){
  const {select,items,trigger}=active,option=items[index];
  close();trigger.focus({preventScroll:true});
  if(!option||select.disabled||(option.selected&&!select.hasAttribute('data-reselect')))return;
  select.selectedIndex=option.index;sync(select);
  select.dispatchEvent(new Event('input',{bubbles:true}));
  select.dispatchEvent(new Event('change',{bubbles:true}));
  sync(select)
 }
 function open(select){
  close();
  const {trigger}=controls.get(select),items=visible(select);
  if(!items.length||select.disabled)return;
  const list=document.createElement('div');list.id='choices-'+(++serial);
  list.setAttribute('role','listbox');list.className='choiceList';
  list.setAttribute('aria-label',trigger.getAttribute('aria-label'));
  active={select,trigger,list,items,index:-1,word:'',time:0};
  items.forEach((option,i)=>{
   const row=document.createElement('div');row.id=list.id+'-'+i;row.setAttribute('role','option');
   row.setAttribute('aria-selected',String(option.selected));
   const name=document.createElement('span');name.textContent=option.textContent;
   row.append(name,icon('check'));list.append(row);
   row.onpointermove=e=>{if(e.pointerType==='mouse'&&active?.list===list)point(i,false)};
   row.onclick=()=>{if(active?.list===list)commit(i)}
  });
  list.onmousedown=e=>e.preventDefault();
  (trigger.closest('dialog')||document.body).append(list);
  trigger.focus({preventScroll:true});trigger.setAttribute('aria-controls',list.id);
  trigger.setAttribute('aria-expanded','true');position();
  if(active)point(Math.max(0,items.findIndex(o=>o.selected)))
 }
 function keydown(event,select){
  if(event.ctrlKey||event.metaKey||event.isComposing)return;
  if(!active&&['/','?'].includes(event.key))return;
  const key=event.key,opened=active?.select===select;
  if(key==='Tab'){close();return}
  if(key==='Escape'&&!opened)return;
  const printable=key.length===1&&!event.altKey;
  if(!printable&&!['Escape','Enter','ArrowUp','ArrowDown','Home','End','PageUp','PageDown'].includes(key))return;
  event.preventDefault();event.stopPropagation();
  if(key==='Escape'){close();return}
  if(!opened)open(select);
  if(!active)return;
  const {index,items}=active;
  if(key==='Enter'||key===' '){if(opened)commit(index);return}
  if(key==='Home')return point(0);
  if(key==='End')return point(items.length-1);
  if(key==='PageUp')return point(Math.max(0,index-6));
  if(key==='PageDown')return point(Math.min(items.length-1,index+6));
  if(key==='ArrowUp'||key==='ArrowDown')return point(index+(key==='ArrowUp'?-1:1));
  const now=performance.now();
  active.word=(now-active.time<750?active.word:'')+key.toLocaleLowerCase();active.time=now;
  const found=items.findIndex(o=>o.textContent.toLocaleLowerCase().startsWith(active.word));
  if(found>=0)point(found)
 }
 function sync(select){
  const entry=controls.get(select);if(!entry)return;
  const {trigger,label}=entry,option=select.selectedOptions[0];
  trigger.hidden=select.hidden;trigger.disabled=select.disabled||!select.options.length;
  label.textContent=option?.textContent||'Choose…';
  trigger.setAttribute('aria-label',(select.getAttribute('aria-label')||'Choose')+' · '+label.textContent);
  if(active?.select===select&&(trigger.hidden||trigger.disabled))close()
 }
 function mount(select){
  if(controls.has(select))return sync(select);
  const trigger=document.createElement('button'),label=document.createElement('span');
  trigger.type='button';trigger.className='choice';trigger.dataset.control=select.id||'task';
  trigger.setAttribute('role','combobox');trigger.setAttribute('aria-haspopup','listbox');
  trigger.setAttribute('aria-expanded','false');
  trigger.append(label,icon('chevron-right'));
  trigger.onclick=()=>active?.select===select?close():open(select);
  trigger.onkeydown=e=>keydown(e,select);
  select.classList.add('choiceSource');select.after(trigger);
  controls.set(select,{trigger,label});sync(select);
  select.addEventListener('change',()=>sync(select));
  new MutationObserver(()=>{
   if(active?.select===select)close();
   sync(select)
  }).observe(select,{attributes:true,attributeFilter:['disabled','hidden','selected'],childList:true,subtree:true})
 }
 document.addEventListener('pointerdown',e=>{
  if(active&&!active.trigger.contains(e.target)&&!active.list.contains(e.target))close()
 },true);
 document.addEventListener('focusin',e=>{if(active&&e.target!==active.trigger)close()});
 document.addEventListener('scroll',e=>{if(active&&e.target!==active.list)close()},true);
 document.addEventListener('close',close,true);
 window.addEventListener('resize',close);window.addEventListener('blur',close);
 return {mount,sync,close,isOpen:()=>!!active}
})();

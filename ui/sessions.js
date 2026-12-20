function sessionReview(project){
 textElement('h3','Session Import');
 const box=textElement('section','');box.className='sessionReview';
 const open=button('Review candidates',()=>load(0));
 textElement('p','Review private excerpts for '+project+'. Only checked items on the current page can be saved.',box);
 const results=textElement('div','',box);
 box.append(open);
 async function load(offset){
  const expected=lastTag;
  open.disabled=true;
  try{
   const data=await api({action:'session-preview',project,offset},expected);
   open.hidden=true;results.replaceChildren();
   const group=data.groups[0];
   textElement('strong',group.folder+' → '+project,results);
   textElement('p',data.total+' distinct excerpts · '+(data.counts.filtered||0)+' messages filtered',results);
   const warnings=Object.entries(data.counts).filter(([key])=>/limit|wal|error|unsafe|unsupported|oversized|malformed/.test(key));
   if(warnings.length)textElement('p','Partial scan · '+warnings.map(([k,n])=>k.replaceAll('_',' ')+' '+n).join(' · '),results);
   const selected=new Set();
   const save=button('Save selected',async()=>{
    const ids=[...selected];
    if(!ids.length||!await confirmAction('Save '+ids.length+' excerpts?',project+' · These notes can appear in future assistant sessions.','Save notes'))return;
    save.disabled=true;
    try{
     const result=await api({action:'session-apply',project,selected:ids},expected);
     $('notice').textContent=result.saved.length+' saved · '+result.skipped+' already present';
     await refresh();
     if(box.isConnected)await load(offset)
    }catch(error){$('notice').textContent=error.message;save.disabled=false}
   });
   save.disabled=true;
   for(const row of data.rows){
    const label=textElement('label','',results),input=document.createElement('input');
    input.type='checkbox';input.onchange=()=>{
     if(input.checked)selected.add(row.id);else selected.delete(row.id);
     save.disabled=!selected.size;save.textContent='Save selected ('+selected.size+')'
    };
    label.append(input);
    const body=textElement('span','',label);
    textElement('small',row.category+' · '+row.client+' · '+row.date.slice(0,10),body);
    textElement('span',row.text,body)
   }
   const bar=textElement('div','',results);bar.className='bar';bar.append(save);
   async function move(next){
    if(!selected.size||await confirmAction('Clear selection?','Changing pages clears unchecked and checked previews. No notes will be saved.','Continue'))await load(next)
   }
   if(offset)bar.append(button('Previous',()=>move(Math.max(0,offset-12))));
   if(offset+data.rows.length<data.total)bar.append(button('Next',()=>move(offset+12)))
  }catch(error){open.hidden=false;$('notice').textContent=error.message}
  finally{open.disabled=false}
 }
}
function continuityPanel(project){
 const parent=textElement('section','');parent.className='continuityPanel';
 const stamp=v=>v?new Date(v).toLocaleString():'No event recorded';
 const call=(action,params={})=>api({action,project,...params},lastTag);
 const notify=error=>{$('notice').textContent=error.message};
 const group=label=>{const el=textElement('details','',parent);textElement('summary',label,el);return el};
 async function load(){
  try{
   const state=await call('continuity');
   parent.replaceChildren();
   const health=group('Hook Health · '+state.gaps.length+' unresolved');
   for(const name of ['codex','claude']){
    const info=state.hooks[name];
    textElement('strong',name==='codex'?'Codex':'Claude Code',health);
    textElement('p',info?info.event+' · Last success '+stamp(info.last_success):'Waiting for a client event',health);
    if(info?.last_error)textElement('small','Last failure · '+stamp(info.last_error)+' · '+(info.error||'worker'),health);
    if(info?.last_fallback)textElement('small','Last fallback · '+stamp(info.last_fallback),health)
   }
   textElement('p','A recorded event does not verify the whole connection.',health);
   health.append(button('Refresh status',load));
   const sessions=group('Recent work · '+state.sessions.length);
   if(!state.sessions.length)textElement('p','No recorded sessions yet.',sessions);
   const ordered=state.sessions.slice().sort((a,b)=>Number(b.pending)-Number(a.pending));
   for(const row of ordered.slice(0,20)){
    const item=textElement('div','',sessions);item.className='workRow';
    textElement('strong',(row.client||'Local')+' · '+row.status,item);
    textElement('small',stamp(row.updated)+' · '+row.work_id,item);
    if(row.source){
     const note=nodes.find(n=>n.path===row.source);
     if(note)item.append(button(row.pending?'Open earlier save':'Open saved work',()=>browse(note)));
     else textElement('p',row.source,item)
    }
    if(row.pending)item.append(button('Skip reminder',async()=>{
     if(!await confirmAction('Skip this reminder?',row.work_id+' · No handoff will be created.','Skip'))return;
     try{await call('skip-work',{id:row.work_id});await load()}catch(e){notify(e)}
    }))
   }
   if(ordered.length>20)textElement('small','Showing the first 20. Use the continuity command for the full list.',sessions);
   const learn=group('Learning Inbox');
   const inner=textElement('div','',learn);
   async function proposals(){
    try{
     const data=await call('learning');
     inner.replaceChildren();
     textElement('p',data.enabled?'Suggestions enabled · eligible statements can be reviewed by another agent':'Off · No new suggestions are stored.',inner);
     inner.append(button(data.enabled?'Turn off':'Enable suggestions',async()=>{
      if(!data.enabled&&!await confirmAction('Enable suggestions?', 'Keep filtered preference and correction excerpts locally for up to 30 days. Review before saving to notes.','Enable'))return;
      try{await call('learning-policy',{enabled:data.enabled?'off':'on'});await proposals()}catch(e){notify(e)}
     }));
     for(const row of data.proposals){
      const item=textElement('div','',inner);item.className='workRow';
      textElement('small','Seen '+row.count+' · '+stamp(row.updated*1000),item);
      textElement('p',row.text,item);
      for(const src of row.possible_conflicts)textElement('small','Check against '+src,item);
      for(const action of ['approve','dismiss'])item.append(button(action==='approve'?'Save note':'Dismiss',async()=>{
       if(action==='approve'&&!await confirmAction('Save this note?',row.text,'Save note'))return;
       try{await call(action,{id:row.id});await refresh();if(inner.isConnected)await proposals()}catch(e){notify(e)}
      }))
     }
     if(!data.proposals.length)textElement('p','No suggestions waiting.',inner);
     if(data.stale.length)textElement('strong','Decisions over 90 days old',inner);
     for(const path of data.stale){
      const n=nodes.find(note=>note.path===path);
      if(n)listNote(n,'Review before relying on this decision',inner);
      else textElement('small',path,inner)
     }
    }catch(e){inner.textContent=e.message}
   }
   learn.ontoggle=()=>{if(learn.open)proposals()};
   if(state.gaps.length)sessions.open=true
  }catch(error){parent.textContent=error.message}
 }
 load()
}
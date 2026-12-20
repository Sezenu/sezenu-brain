// The on-disk grammar follows brain.read_note. Presentation happens afterwards.
function parseNote(path,raw){
 const parts=path.split('/'),stem=parts.pop().replace(/\.md$/i,'');
 const text=raw.replace(/^\uFEFF/,'').replace(/\r\n?/g,'\n').trim();
 const h=text.match(/^# +(.+)$/m);
 const name=h?h[1].trim():stem;
 const project=parts[0]==='Projects'&&parts.length>1?parts[1]:parts[0]||'Shared';
 const meta=text.match(/^# [^\n]+\n\nKind: (\w+) *\nCreated: (\S+) *\n(?:(?:Project|Home): \[\[.*?\]\]\n)?/);
 let kind='note',created='',taskId='',body=text;
 if(meta){
  created=meta[2];body=text.slice(meta[0].length);
  if(['note','preference','decision','handoff'].includes(meta[1]))kind=meta[1];
  const task=body.match(/^Task ID: ([a-f0-9]{12})(?:\n|$)/);
  if(task&&['task','completion'].includes(meta[1])&&parts[0]==='Projects'&&parts.length===2){
   kind=meta[1];taskId=task[1];body=body.slice(task[0].length);
  }
 }else if(h?.index===0){body=text.slice(h[0].length)}
 body=body.trim();
 return {path,raw:text,name,project,kind,created,taskId,body};
}
function displayBody(note){
 let text=note.body;
 if(note.path==='Brain.md')text=text.replace(/^<!-- sezenu-brain-v1 -->\n# .+\n+/,'');
 return text.replace(/\n\n## Related\n\n?(?:- \[\[[^\n]+\]\]\n?)+$/,'')
   .replace(/^## (.*)$/gm,'$1').replace(/\[\[([^\]|#]+)(?:#[^\]|]*)?(?:\|([^\]]+))?\]\]/g,(_,name,label)=>label||name).trim();
}

// The on-disk grammar follows brain.read_note. Presentation happens afterwards.
function parseNote(path,raw){
 const parts=path.split('/'),stem=parts.pop().replace(/\.md$/i,'');
 const whole=raw.replace(/^\uFEFF/,'').replace(/\r\n?/g,'\n').trim();
 let text=whole;
 const h=text.match(/^# +(.+)$/m);
 const name=h?h[1].trim():stem;
 const project=parts[0]==='Projects'&&parts.length>1?parts[1]:parts[0]||'Shared';
 const fields=/^# [^\n]+\n\nKind: (\w+) *\nCreated: (\S+) *\n(?:(?:Project|Home): \[\[.*?\]\]\n)?/;
 let meta=text.match(fields);
 // Editors such as Obsidian put a properties block above the generated heading.
 const front=meta?null:text.match(/^---\n(?:[\s\S]*?\n)?---\n\s*(?=# )/);
 if(front){const below=text.slice(front[0].length),found=below.match(fields);if(found){meta=found;text=below}}
 let kind='note',created='',taskId='',body=text;
 if(meta&&parts[0]==='Projects'&&parts[2]==='Imported'){
  body=text.slice(meta[0].length);
 }else if(meta){
  created=meta[2];body=text.slice(meta[0].length);
  if(['note','preference','decision','handoff'].includes(meta[1]))kind=meta[1];
  const task=body.match(/^Task ID: ([a-f0-9]{12})(?:\n|$)/);
  if(task&&['task','completion'].includes(meta[1])&&parts[0]==='Projects'&&parts.length===2){
   kind=meta[1];taskId=task[1];body=body.slice(task[0].length);
  }
 }else if(h?.index===0){body=text.slice(h[0].length)}
 body=body.trim();
 return {path,raw:whole,name,project,kind,created,taskId,body};
}
function displayBody(note){
 let text=note.body;
 if(note.path==='Brain.md')text=text.replace(/^<!-- sezenu-brain-v1 -->\n# .+\n+/,'');
 return text.replace(/\n\n## Related\n\n?(?:- \[\[[^\n]+\]\]\n?)+$/,'')
   .replace(/^## (.*)$/gm,'$1').replace(/\[\[([^\]|#]+)(?:#[^\]|]*)?(?:\|([^\]]+))?\]\]/g,(_,name,label)=>label||name).trim();
}

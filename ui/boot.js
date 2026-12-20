document.querySelectorAll('select').forEach(choices.mount);
let lastLargeScan=Date.now();
if(liveMode){
 $('method').hidden=false;
 $('method').append(new Option(features.encoder?'Hybrid':'Ranked search','semantic'));
 if(features.chat)$('method').append(new Option('Local chat','chat'));
 $('vaultSwitch').disabled=true;$('demo').hidden=true;$('folder').parentElement.hidden=true;
 $('choose').hidden=true;$('try').hidden=true;$('startNote').textContent='Reading the local notebook…';
 refresh();setInterval(()=>{if(nodes.length<650||Date.now()-lastLargeScan>20000){lastLargeScan=Date.now();refresh()}},5000);document.addEventListener('visibilitychange',refresh);
}else if(['#demo','#replay'].includes(location.hash)){
 $('demo').click();
 if(location.hash==='#replay')openPage('replay');
}

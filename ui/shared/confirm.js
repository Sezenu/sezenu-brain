// Explicit, cancellable confirmation with the same palette and modal focus behavior.
function confirmAction(title,detail,action){
 const modal=document.createElement('dialog');
 modal.className='confirmAction';modal.setAttribute('aria-label',title);
 textElement('h2',title,modal);textElement('p',detail,modal);
 const bar=textElement('div','',modal);bar.className='bar';
 const cancel=button('Cancel',()=>modal.close());
 const accept=button(action,()=>modal.close('accept'));
 bar.append(cancel,accept);document.body.append(modal);
 return new Promise(resolve=>{
  modal.onclose=()=>{modal.remove();resolve(modal.returnValue==='accept')};
  modal.showModal();cancel.focus()
 })
}

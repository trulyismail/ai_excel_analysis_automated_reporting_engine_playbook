const job = document.querySelector('#job');
if (job) {
 const active = !['complete', 'failed'].includes(job.dataset.status);
 let failures=0;
 async function poll() {
  try {
   const response = await fetch('/api/jobs/' + job.dataset.id);
   if(response.status===401) { location.href='/login'; return; }
   if(!response.ok) throw new Error('Status unavailable');
   const data=await response.json(); failures=0;
   document.querySelector('#status').textContent=data.status;
   document.querySelector('#email-status').textContent=data.email_status.replaceAll('_',' ');
   if(['complete','failed'].includes(data.status) && (data.status!==job.dataset.status || data.email_status!==job.dataset.email)) { location.reload(); return; }
  } catch(e) { failures++; if(failures>=3) document.querySelector('#error').textContent='Connection interrupted. Reconnecting; processing continues in the background.'; }
  setTimeout(poll, 2500);
 }
 if(active) setTimeout(poll,1500);
}

const uploadForm=document.querySelector('#upload-form');
if(uploadForm){
 const input=uploadForm.querySelector('input[type=file]');
 const zone=document.querySelector('#drop-zone');
 const label=document.querySelector('#file-label');
 const error=document.querySelector('#file-error');
 const button=document.querySelector('#upload-button');
 function validate(){
  const file=input.files[0]; error.textContent='';button.disabled=false;
  label.textContent=file?file.name:'Drop your workbook here';
  if(file && (!file.name.toLowerCase().endsWith('.xlsx') || file.size>Number(input.dataset.maxBytes))){
   error.textContent='Choose an .xlsx workbook within the displayed file-size limit.';button.disabled=true;return false;
  }
  return !!file;
 }
 input.addEventListener('change',validate);
 zone.addEventListener('dragover',event=>{event.preventDefault();zone.classList.add('drag-over');});
 zone.addEventListener('dragleave',()=>zone.classList.remove('drag-over'));
 zone.addEventListener('drop',event=>{event.preventDefault();zone.classList.remove('drag-over');if(event.dataTransfer.files.length!==1){error.textContent='Upload one workbook at a time.';return;}input.files=event.dataTransfer.files;validate();});
 uploadForm.addEventListener('submit',event=>{if(!validate()){event.preventDefault();return;}button.disabled=true;button.textContent='Uploading workbook...';});
}

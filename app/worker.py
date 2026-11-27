"""Run exactly one worker. OS lock prevents duplicate workers on a single host."""
import json, os, time, hashlib, multiprocessing
from pathlib import Path
from app import store, settings
from app import tenancy
from app.settings import DATA, UPLOADS
from app.services import narrate, payload, send, email_configured
from tools.analyze_sales import analyze, ValidationError

def lock_worker():
 handle=open(DATA/'worker.lock','a+b'); handle.seek(0); handle.write(b'0'); handle.flush(); handle.seek(0)
 try:
  if os.name=='nt':
   import msvcrt; msvcrt.locking(handle.fileno(),msvcrt.LK_NBLCK,1)
  else:
   import fcntl; fcntl.flock(handle,fcntl.LOCK_EX|fcntl.LOCK_NB)
 except OSError: raise SystemExit('Another worker is already running.')
 return handle

def recover():
 with store.connect() as c:
  c.execute("UPDATE jobs SET status='queued' WHERE status IN ('validating','calculating','writing')")
  c.execute("UPDATE jobs SET status='complete',email_status='uncertain' WHERE status='sending'")

def deliver(job,result):
 if not email_configured():
  store.update(job['id'],status='complete',email_status='not_configured'); return
 body=json.loads(job['email_payload']) if job['email_payload'] else payload(job,result)
 store.update(job['id'],status='sending',email_status='sending',email_attempt=job['email_attempt'] or time.time(),email_payload=json.dumps(body))
 state,remote=send(body,job['id'])
 store.update(job['id'],status='complete',email_status=state,email_id=remote)

def process(job):
 id=job['id']; path=tenancy.uploads()/(id+'.xlsx')
 try:
  if job['result']:
   result=json.loads(job['result'])
  else:
   store.update(id,status='validating')
   if job.get('source_hash'):
    with path.open('rb') as source: actual_hash=hashlib.file_digest(source,'sha256').hexdigest()
    if actual_hash!=job['source_hash']: raise ValidationError('Uploaded file changed after submission. Please upload again.')
   store.update(id,status='calculating')
   result=analyze(path,json.loads(job['profile']) if job.get('profile') else None,job.get('currency'))
   result['source_hash']=job.get('source_hash')
   result['profile_name']=json.loads(job['profile']).get('name','Sales') if job.get('profile') else 'Legacy pilot profile'
   store.update(id,status='calculating')
   store.update(id,status='writing')
   result=narrate(result)
   store.update(id,result=json.dumps(result))
  deliver(store.get(id),result)
 except ValidationError as e: store.update(id,status='failed',error=str(e))
 except Exception: store.update(id,status='failed',error='Processing failed. Check configuration and resubmit the workbook; no successful report is claimed.')
 finally: path.unlink(missing_ok=True)

def cleanup():
 now=time.time()
 with store.connect() as c:
  c.execute('DELETE FROM jobs WHERE created < ?',(now-30*86400,))
  c.execute('DELETE FROM events WHERE created < ?',(now-30*86400,))
  c.execute('DELETE FROM oauth_states WHERE created < ?',(now-600,))
  c.execute('DELETE FROM ai_usage WHERE created < ?',(now-90*86400,))
  c.execute('DELETE FROM login_attempts WHERE started < ?',(now-600,))
 for p in tenancy.uploads().glob('*.xlsx'):
  if p.stat().st_mtime<now-86400:
   job=store.get(p.stem)
   if job and job['status']=='queued': store.update(p.stem,status='failed',error='Upload expired before processing. Please upload again.')
   p.unlink(missing_ok=True)

def tick(isolate=False):
 with store.connect() as c:
  c.execute('BEGIN IMMEDIATE')
  row=c.execute("SELECT * FROM jobs WHERE status='queued' ORDER BY created LIMIT 1").fetchone()
  if not row: return False
  c.execute("UPDATE jobs SET status='validating',updated=? WHERE id=?",(time.time(),row['id']))
 if isolate:
  child=multiprocessing.Process(target=process_scoped,args=(dict(row),tenancy.current.get())); child.start(); started=time.monotonic()
  while child.is_alive() and time.monotonic()-started<settings.JOB_TIMEOUT_SECONDS:
   (DATA/'worker.heartbeat').touch(); child.join(1)
  if child.is_alive(): child.terminate(); child.join(10)
  job=store.get(row['id'])
  if job and job['status'] not in ('complete','failed'):
   if job['status']=='sending': store.update(row['id'],status='complete',email_status='uncertain')
   else: store.update(row['id'],status='failed',error=f'Processing stopped or exceeded the {settings.JOB_TIMEOUT_SECONDS}-second limit. Review the workbook and retry.')
   (tenancy.uploads()/(row['id']+'.xlsx')).unlink(missing_ok=True)
 else: process(dict(row))
 return True

def process_scoped(job,account):
 with tenancy.use(account): process(job)

def main():
 lock=lock_worker(); last=0; recovered=set()
 while True:
  (DATA/'worker.heartbeat').touch()
  maintenance=time.time()-last>60; worked=False
  for account in [None,*tenancy.accounts()]:
   with tenancy.use(account):
    key=account['key'] if account else 'legacy'
    if key not in recovered: recover();recovered.add(key)
    if maintenance: cleanup()
    worked=tick(isolate=True) or worked
    (DATA/'worker.heartbeat').touch()
  if maintenance: last=time.time()
  if not worked: time.sleep(1)
if __name__=='__main__': main()

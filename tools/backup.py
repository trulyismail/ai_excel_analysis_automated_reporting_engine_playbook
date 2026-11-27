"""Online SQLite backup, integrity verification and bounded local retention."""
import json,os,sqlite3,time
from pathlib import Path
from datetime import datetime,timezone
from app.settings import DATA,env,positive_setting
from app.store import DB
from app import tenancy

def create_backup():
 destination=Path(env('BACKUP_DIR',str(DATA/'backups'))).resolve()
 account=tenancy.current.get()
 if account: destination=destination/'workspaces'/account['key']
 destination.mkdir(parents=True,exist_ok=True,mode=0o700)
 stamp=datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ');target=destination/f'ledger-{stamp}.sqlite3';temporary=target.with_suffix('.partial')
 try:
  source=sqlite3.connect(tenancy.directory()/'reports.sqlite3' if account else DB);backup=sqlite3.connect(temporary)
  try:
   source.backup(backup)
   if backup.execute('PRAGMA integrity_check').fetchone()[0]!='ok': raise RuntimeError('Backup integrity check failed.')
   backup.commit()
  finally: backup.close();source.close()
  temporary.replace(target)
  if os.name!='nt': target.chmod(0o600)
  if account:
   credentials=tenancy.directory()/'.env'
   if credentials.exists():
    import shutil
    shutil.copy2(credentials,destination/'.env')
    if os.name!='nt': (destination/'.env').chmod(0o600)
  status=(tenancy.directory() if account else DATA)/'backup-status.json';tmp=status.with_suffix('.tmp');tmp.write_text(json.dumps({'created':time.time(),'file':target.name,'verified':True}));tmp.replace(status)
  cutoff=time.time()-positive_setting('BACKUP_RETENTION_DAYS',14)*86400
  for old in destination.glob('ledger-*.sqlite3'):
   if old.is_file() and not old.is_symlink() and old.stat().st_mtime<cutoff: old.unlink()
  return target
 except Exception:
  temporary.unlink(missing_ok=True);raise
def create_all_backups():
 outputs=[]
 for account in [None,*tenancy.accounts()]:
  with tenancy.use(account): outputs.append(create_backup())
 return outputs

if __name__=='__main__':
 outputs=create_all_backups();print('Verified database backups created:',len(outputs))

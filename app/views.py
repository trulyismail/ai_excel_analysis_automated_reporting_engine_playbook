import json,time
from decimal import Decimal,InvalidOperation
from datetime import datetime
from zoneinfo import ZoneInfo
from app import store,settings
from app.settings import DATA,env

def number(value):
 if value is None: return 'N/A'
 try: return f'{Decimal(str(value)):,.2f}'
 except InvalidOperation: return str(value)
def integer(value): return f'{int(value):,}'
def timestamp(value): return datetime.fromtimestamp(float(value),ZoneInfo(settings.APP_TIMEZONE)).strftime('%d %b %Y, %H:%M')
def worker_alive():
 p=DATA/'worker.heartbeat';return p.exists() and time.time()-p.stat().st_mtime<120

def dashboard():
 with store.connect() as c:
  counts={r['status']:r['n'] for r in c.execute('SELECT status,count(*) AS n FROM jobs GROUP BY status')}
  latest=c.execute("SELECT id,filename,result,created FROM jobs WHERE result IS NOT NULL ORDER BY created DESC LIMIT 1").fetchone()
 return {'total':sum(counts.values()),'complete':counts.get('complete',0),'failed':counts.get('failed',0),'active':sum(v for k,v in counts.items() if k not in ('complete','failed')),'latest':dict(latest) if latest else None,'result':json.loads(latest['result']) if latest else None}

def chart(rows):
 rows=rows[-12:];maximum=max([abs(float(r['revenue'])) for r in rows]+[1])
 return [{'label':r['name'],'value':r['revenue'],'height':round(abs(float(r['revenue']))/maximum*100,2),'negative':float(r['revenue'])<0} for r in rows]

def operations():
 from app.security import allowed_recipients
 from app import tenancy
 backup=(tenancy.directory() if tenancy.current.get() else DATA)/'backup-status.json'
 try: backup_state=json.loads(backup.read_text())
 except (OSError,ValueError): backup_state=None
 return {'worker':worker_alive(),'production':env('APP_ENV')=='production','secure_cookies':env('COOKIE_SECURE','false').lower()=='true','hashed_password':bool(env('APP_PASSWORD_HASH')),'allowlist':sorted(allowed_recipients()),'backup':backup_state,'timezone':settings.APP_TIMEZONE,'upload_mb':settings.MAX_UPLOAD_MB,'rows':settings.MAX_DATA_ROWS,'timeout':settings.JOB_TIMEOUT_SECONDS}

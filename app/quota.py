"""Atomic app-level AI budgets. Provider account limits are separate observations."""
import json,time,uuid
from datetime import datetime,timedelta
from zoneinfo import ZoneInfo
from app import store,settings
class QuotaExceeded(ValueError): pass
HEADERS=('x-ratelimit-limit-requests','x-ratelimit-remaining-requests','x-ratelimit-reset-requests','x-ratelimit-limit-tokens','x-ratelimit-remaining-tokens','x-ratelimit-reset-tokens','retry-after')
def periods():
 now=datetime.now(ZoneInfo(settings.APP_TIMEZONE))
 return now.strftime('%Y-%m-%d'),now.strftime('%Y-%m')
def reserve(model,tokens,reservation_id=None):
 from app import tenancy
 day,month=periods();id=reservation_id or str(uuid.uuid4())
 with store.connect() as c:
  c.execute('BEGIN IMMEDIATE')
  daily=c.execute('SELECT count(*) FROM ai_usage WHERE day=?',(day,)).fetchone()[0]
  monthly=c.execute('SELECT count(*),COALESCE(sum(COALESCE(total_tokens,reserved_tokens)),0) FROM ai_usage WHERE month=?',(month,)).fetchone()
  if daily>=settings.AI_DAILY_REQUEST_LIMIT: raise QuotaExceeded('Daily AI request limit reached.')
  if monthly[0]>=settings.AI_MONTHLY_REQUEST_LIMIT: raise QuotaExceeded('Monthly AI request limit reached.')
  if monthly[1]+tokens>settings.AI_MONTHLY_TOKEN_LIMIT: raise QuotaExceeded('Monthly AI token budget reached.')
  if tenancy.current.get():
   with tenancy.use(None): reserve(model,tokens,id)
  c.execute('INSERT INTO ai_usage VALUES(?,?,?,?,?,?,?,?,?)',(id,time.time(),day,month,model,tokens,None,'reserved','{}'))
 return id
def record(id,status,response=None):
 from app import tenancy
 if tenancy.current.get():
  with tenancy.use(None): record(id,status,response)
 total=None;headers={}
 if response is not None:
  headers={k:str(getattr(response,'headers',{}).get(k))[:100] for k in HEADERS if getattr(response,'headers',{}).get(k) is not None}
  try:
   usage=response.json().get('usage',{});value=usage.get('total_tokens')
   if isinstance(value,int) and not isinstance(value,bool) and value>=0: total=value
  except Exception: pass
 with store.connect() as c:
  c.execute('UPDATE ai_usage SET status=?,total_tokens=?,headers=? WHERE id=?',(status,total,json.dumps(headers),id))
def summary():
 day,month=periods()
 with store.connect() as c:
  daily=c.execute('SELECT count(*) FROM ai_usage WHERE day=?',(day,)).fetchone()[0]
  row=c.execute('SELECT count(*),COALESCE(sum(COALESCE(total_tokens,reserved_tokens)),0),COALESCE(sum(total_tokens),0),COALESCE(sum(CASE WHEN total_tokens IS NULL THEN reserved_tokens ELSE 0 END),0) FROM ai_usage WHERE month=?',(month,)).fetchone()
  latest=c.execute("SELECT created,model,headers FROM ai_usage WHERE headers!='{}' ORDER BY created DESC LIMIT 1").fetchone()
  recent=[dict(r) for r in c.execute('SELECT created,model,status,total_tokens,reserved_tokens FROM ai_usage ORDER BY created DESC LIMIT 15')]
  since=(datetime.strptime(day,'%Y-%m-%d')-timedelta(days=6)).strftime('%Y-%m-%d')
  daily_rows={r['day']:r['n'] for r in c.execute('SELECT day,count(*) AS n FROM ai_usage WHERE day>=? GROUP BY day',(since,))}
 history=[]
 for offset in range(6,-1,-1):
  d=(datetime.strptime(day,'%Y-%m-%d')-timedelta(days=offset)).strftime('%Y-%m-%d');history.append({'day':d,'requests':daily_rows.get(d,0)})
 return {'day':day,'month':month,'timezone':settings.APP_TIMEZONE,'daily_requests':daily,'monthly_requests':row[0],'accounted_tokens':row[1],'confirmed_tokens':row[2],'reserved_tokens':row[3],'daily_limit':settings.AI_DAILY_REQUEST_LIMIT,'monthly_limit':settings.AI_MONTHLY_REQUEST_LIMIT,'token_limit':settings.AI_MONTHLY_TOKEN_LIMIT,'daily_percent':min(100,100*daily/settings.AI_DAILY_REQUEST_LIMIT),'monthly_percent':min(100,100*row[0]/settings.AI_MONTHLY_REQUEST_LIMIT),'token_percent':min(100,100*row[1]/settings.AI_MONTHLY_TOKEN_LIMIT),'provider':{'at':latest['created'],'model':latest['model'],'headers':json.loads(latest['headers'])} if latest else None,'recent':recent,'history':history,'history_max':max([r['requests'] for r in history]+[1])}

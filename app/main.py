import hashlib, hmac, json, secrets, time, uuid, re
from datetime import datetime, timezone
from pathlib import Path
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request, UploadFile, File, Form, HTTPException
from fastapi.responses import HTMLResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from starlette.middleware.sessions import SessionMiddleware
from app import store, settings, security, quota, views
from app import tenancy
from app.settings import ROOT, DATA, UPLOADS, env
from app.services import TEMPLATES, render_report, email_setup_issue, public_origin

@asynccontextmanager
async def lifespan(app):
 if env('APP_LOGIN_MODE','both') not in ('password','google','both'): raise RuntimeError('APP_LOGIN_MODE must be password, google or both.')
 if not (security.password_enabled() or security.google_enabled()) or len(env('SESSION_SECRET'))<32: raise RuntimeError('Configure an application sign-in method and a SESSION_SECRET of at least 32 characters.')
 if security.google_enabled():
  from app.google_login import redirect_uri as login_redirect_uri
  login_redirect_uri()
 if env('APP_ENV')=='production':
  if env('COOKIE_SECURE').lower()!='true' or (security.password_enabled() and not env('APP_PASSWORD_HASH')): raise RuntimeError('Production requires secure cookies and a hash for password sign-in.')
  if security.password_enabled() and not security.allowed_recipients(): raise RuntimeError('Production requires an explicit email recipient allowlist for the legacy workspace.')
  if security.google_enabled() and len(env('WORKSPACE_TOKEN_KEY'))<32: raise RuntimeError('Production requires a WORKSPACE_TOKEN_KEY of at least 32 characters.')
  from app.google_oauth import redirect_uri
  if not redirect_uri().startswith('https://'): raise RuntimeError('Production requires an HTTPS OAuth callback.')
 yield
app=FastAPI(lifespan=lifespan,docs_url=None,redoc_url=None,openapi_url=None)
app.mount('/static',StaticFiles(directory=ROOT/'app/static'),name='static')
TEMPLATES.filters.update(number=views.number,integer=views.integer,timestamp=views.timestamp)
def valid_session(request):
 return security.session_valid(request.session)
def signed_in(request):
 if not valid_session(request): raise HTTPException(401,'Please sign in.')
def csrf(request,token):
 if not token or not hmac.compare_digest(token,request.session.get('csrf','')): raise HTTPException(403,'Invalid form token. Reload the page.')
def page(name,**kw): return HTMLResponse(TEMPLATES.get_template(name).render(**kw))

def login_view(request,error=''):
 return page('login.html',csrf=request.session['csrf'],error=error,minimal=True,
             google_login=security.google_enabled(),password_login=security.password_enabled())
@app.middleware('http')
async def headers(request,call_next):
 response=await call_next(request)
 response.headers['X-Content-Type-Options']='nosniff'
 response.headers['X-Frame-Options']='DENY'
 response.headers['Referrer-Policy']='same-origin'
 response.headers['Cache-Control']='no-store'
 response.headers['Content-Security-Policy']="default-src 'self'; style-src 'self' 'unsafe-inline'; script-src 'self'; form-action 'self'; frame-ancestors 'none'"
 return response
@app.get('/login',response_class=HTMLResponse)
def login_page(request:Request):
 request.session.setdefault('csrf',secrets.token_urlsafe(32))
 return login_view(request,request.session.pop('login_error',''))
@app.post('/login')
def login(request:Request,username:str=Form(),password:str=Form(),token:str=Form()):
 csrf(request,token)
 if not security.password_enabled(): raise HTTPException(403,'Use Google to sign in to this workspace.')
 attempt_key=security.login_attempt(request.client.host)
 if attempt_key is None: raise HTTPException(429,'Too many attempts. Try again in ten minutes.')
 if not (hmac.compare_digest(username.encode(),env('APP_USER','admin').encode()) and security.verify_password(password)):
  return login_view(request,'Username or password is incorrect.')
 security.clear_attempts(attempt_key);security.establish_session(request.session,username)
 return RedirectResponse('/',303)
@app.post('/logout')
def logout(request:Request,token:str=Form()):
 csrf(request,token); request.session.clear(); return RedirectResponse('/login',303)
@app.get('/')
def home(request:Request):
 if not valid_session(request): return RedirectResponse('/login',303)
 alive=views.worker_alive()
 dash=views.dashboard()
 return page('home.html',jobs=store.recent(),csrf=request.session['csrf'],submission=str(uuid.uuid4()),worker=alive,readiness=readiness(),profile=json.loads((ROOT/'config/sales.json').read_text()),upload_mb=settings.MAX_UPLOAD_MB,max_rows=f'{settings.MAX_DATA_ROWS:,}',active='reports',dash=dash,chart=views.chart(dash['result']['months']) if dash['result'] else [],usage=quota.summary())
@app.post('/jobs')
async def upload(request:Request,file:UploadFile=File(),token:str=Form(),submission:str=Form()):
 signed_in(request); csrf(request,token)
 try: uuid.UUID(submission)
 except ValueError: raise HTTPException(400,'Invalid submission identifier.')
 with store.connect() as c: old=c.execute('SELECT id FROM jobs WHERE submission=?',(submission,)).fetchone()
 if old: return RedirectResponse('/jobs/'+old['id'],303)
 filename=(file.filename or '').replace('\\','/').split('/')[-1][:150]
 if not filename.lower().endswith('.xlsx'): raise HTTPException(400,'Upload an .xlsx file.')
 id=str(uuid.uuid4()); path=tenancy.uploads()/(id+'.xlsx'); size=0
 try:
  with path.open('wb') as stream:
   while chunk:=await file.read(1024*1024):
    size+=len(chunk)
    if size>settings.MAX_UPLOAD_MB*1024*1024: raise HTTPException(413,f'Maximum file size is {settings.MAX_UPLOAD_MB} MB.')
    stream.write(chunk)
  profile=(ROOT/'config/sales.json').read_text()
  json.loads(profile)
  with path.open('rb') as source: source_hash=hashlib.file_digest(source,'sha256').hexdigest()
  with store.connect() as c:
   c.execute('BEGIN IMMEDIATE')
   if c.execute("SELECT count(*) FROM jobs WHERE status NOT IN ('complete','failed')").fetchone()[0]>=settings.MAX_PENDING_JOBS: raise HTTPException(429,'The processing queue is full. Wait for a report to finish before uploading again.')
   c.execute('INSERT OR IGNORE INTO jobs(id,submission,filename,status,created,updated,profile,currency,source_hash) VALUES(?,?,?,?,?,?,?,?,?)',(id,submission,filename,'queued',time.time(),time.time(),profile,env('REPORT_CURRENCY','USD'),source_hash))
   actual=c.execute('SELECT id FROM jobs WHERE submission=?',(submission,)).fetchone()['id']
  if actual!=id: path.unlink(missing_ok=True)
 except Exception:
  path.unlink(missing_ok=True); raise
 finally: await file.close()
 return RedirectResponse('/jobs/'+actual,303)
@app.get('/jobs/{id}')
def job_page(id:str,request:Request):
 signed_in(request); job=store.get(id)
 if not job: raise HTTPException(404,'Report not found.')
 return page('job.html',job=job,csrf=request.session['csrf'],email_issue=email_setup_issue(),active='reports',r=json.loads(job['result']) if job['result'] else None,chart=views.chart(json.loads(job['result'])['months']) if job['result'] else [])
@app.get('/api/jobs/{id}')
def progress(id:str,request:Request):
 signed_in(request); job=store.get(id)
 if not job: raise HTTPException(404)
 return {k:job[k] for k in ('id','status','error','email_status','updated')}
@app.get('/jobs/{id}/report',response_class=HTMLResponse)
def report(id:str,request:Request):
 signed_in(request); job=store.get(id)
 if not job or not job['result']: raise HTTPException(404,'Report not available.')
 return HTMLResponse(render_report(job,json.loads(job['result'])))
@app.post('/jobs/{id}/retry-email')
def retry_email(id:str,request:Request,token:str=Form()):
 signed_in(request); csrf(request,token)
 issue=email_setup_issue()
 if issue: raise HTTPException(409,issue)
 with store.connect() as c:
  c.execute('BEGIN IMMEDIATE'); job=c.execute('SELECT * FROM jobs WHERE id=?',(id,)).fetchone()
  if not job or not job['result'] or job['status']!='complete' or job['email_status'] not in ('failed','not_configured','needs_reconnect','recipient_blocked'): raise HTTPException(409,'Delivery cannot be retried in this state. Uncertain sends require provider reconciliation.')
  c.execute("UPDATE jobs SET status='queued',updated=? WHERE id=?",(time.time(),id))
 return RedirectResponse('/jobs/'+id,303)


def readiness():
 from app.services import email_configured, configured
 return {'ai':configured('GROQ_API_KEY'),'email':email_configured(),'auth_mode':env('GMAIL_AUTH_MODE','oauth'),'recipient':bool(env('REPORT_RECIPIENT_EMAIL')),'email_issue':email_setup_issue()}

@app.get('/api/readiness')
def readiness_api(request:Request):
 signed_in(request)
 status=readiness(); heartbeat=DATA/'worker.heartbeat'
 status['worker']=heartbeat.exists() and time.time()-heartbeat.stat().st_mtime<120
 return status

@app.post('/auth/google/connect')
def connect_google(request:Request,token:str=Form()):
 signed_in(request); csrf(request,token)
 from app.google_oauth import begin, OAuthError
 request.session.setdefault('oauth_binding',secrets.token_urlsafe(32))
 try: return RedirectResponse(begin(request.session['oauth_binding']),303)
 except OAuthError as e: raise HTTPException(400,str(e))

@app.post('/auth/google/login')
def google_login(request:Request,token:str=Form(),remember:bool=Form(False),next_path:str=Form('/')):
 csrf(request,token)
 if not security.google_enabled(): raise HTTPException(400,'Google sign-in is not configured.')
 attempt_key=security.login_attempt(request.client.host)
 if attempt_key is None: raise HTTPException(429,'Too many attempts. Try again in ten minutes.')
 request.session['login_attempt_key']=attempt_key
 from app.google_login import begin,LoginError
 request.session['login_binding']=secrets.token_urlsafe(32)
 request.session['login_next']=next_path if re.fullmatch(r'/jobs/[a-f0-9-]{36}',next_path) else '/'
 try: return RedirectResponse(begin(request.session['login_binding'],remember),303)
 except LoginError as e: raise HTTPException(400,str(e))

@app.get('/auth/google/login/callback')
def google_login_callback(request:Request,state:str='',code:str='',error:str=''):
 from app.google_login import finish,LoginError
 request.session.setdefault('csrf',secrets.token_urlsafe(32))
 message=''
 try:
  if not security.google_enabled(): raise LoginError('Google sign-in is not configured.')
  if error: raise LoginError('Sign-in was cancelled. You can try again when you are ready.')
  email,subject,remember=finish(state,request.session.pop('login_binding',''),code)
  destination=request.session.pop('login_next','/')
  security.clear_attempts(request.session.pop('login_attempt_key',''))
  security.establish_session(request.session,email,remember,subject)
 except LoginError as e: message=str(e)
 if message:
  request.session['login_error']=message
  return RedirectResponse(public_origin()+'/login',303)
 return RedirectResponse(public_origin()+destination,303)

@app.get('/auth/google/callback')
def google_callback(request:Request,state:str='',code:str='',error:str=''):
 # Reuse the already-registered Gmail callback for dashboard identity when
 # GOOGLE_LOGIN_REDIRECT_URI points here. State records keep the flows separate.
 with store.global_connect() as c:
  login_state=c.execute('SELECT 1 FROM google_login_states WHERE state=?',(state,)).fetchone()
 if login_state: return google_login_callback(request,state,code,error)
 signed_in(request)
 from app.google_oauth import finish, OAuthError
 if error: raise HTTPException(400,'Google connection was cancelled or denied. Start Connect Gmail again.')
 if not code or not state: raise HTTPException(400,'Missing Google authorization response.')
 try: finish(state,request.session.get('oauth_binding',''),code)
 except OAuthError as e: raise HTTPException(400,str(e))
 return RedirectResponse(public_origin()+'/',303)

@app.exception_handler(HTTPException)
async def friendly_error(request:Request,exc:HTTPException):
 from fastapi.responses import JSONResponse
 if request.url.path.startswith('/api/'):
  return JSONResponse({'detail':exc.detail},status_code=exc.status_code)
 return HTMLResponse(TEMPLATES.get_template('error.html').render(status=exc.status_code,message=exc.detail),status_code=exc.status_code)

class UploadBodyLimit:
 def __init__(self, app): self.app=app
 async def __call__(self,scope,receive,send):
  if scope['type']!='http' or scope['method']!='POST':
   return await self.app(scope,receive,send)
  is_upload=scope['path'] in ('/jobs','/api/uploads')
  if is_upload:
   session=scope.get('session',{})
   if not security.session_valid(session):
    return await Response('Please sign in before uploading.',status_code=401)(scope,receive,send)
  import tempfile
  limit=(settings.MAX_UPLOAD_MB+2)*1024*1024 if is_upload else 65536; total=0
  with tempfile.SpooledTemporaryFile(max_size=1024*1024,mode='w+b') as spool:
   while True:
    message=await receive()
    if message['type']=='http.disconnect': return
    chunk=message.get('body',b''); total+=len(chunk)
    if total>limit:
     return await Response('Request body exceeds the allowed size.',status_code=413)(scope,receive,send)
    spool.write(chunk)
    if not message.get('more_body'): break
   spool.seek(0);finished=False
   async def replay():
    nonlocal finished
    if not finished:
     chunk=spool.read(1024*1024);finished=spool.tell()==total
     return {'type':'http.request','body':chunk,'more_body':not finished}
    return await receive()
   await self.app(scope,replay,send)
app.add_middleware(UploadBodyLimit)
app.add_middleware(tenancy.WorkspaceMiddleware)
app.add_middleware(SessionMiddleware,secret_key=env('SESSION_SECRET'),same_site='lax',https_only=env('COOKIE_SECURE','false').lower()=='true',max_age=604800)

@app.get('/sample-workbook')
def sample_workbook(request:Request):
 signed_in(request)
 from fastapi.responses import FileResponse
 path=ROOT/'output/business-demo/Northstar_2025_Business_Sales_Demo.xlsx'
 if not path.exists(): path=ROOT/'.tmp/sample_sales.xlsx'
 if not path.exists(): raise HTTPException(404,'Generate the fictional sample with python -m tools.create_sample.')
 return FileResponse(path,filename=path.name,media_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')

@app.get('/usage')
def usage_page(request:Request):
 signed_in(request)
 return page('usage.html',csrf=request.session['csrf'],active='usage',usage=quota.summary(),model=env('GROQ_MODEL','openai/gpt-oss-20b'))

@app.get('/api/usage')
def usage_api(request:Request):
 signed_in(request);return quota.summary()

@app.get('/operations')
def operations_page(request:Request):
 signed_in(request)
 return page('operations.html',csrf=request.session['csrf'],active='operations',ops=views.operations(),readiness=readiness())

@app.get('/health/live')
def live(): return {'status':'ok'}

@app.get('/health/ready')
def health_ready():
 from fastapi.responses import JSONResponse
 try:
  with store.connect() as c: c.execute('SELECT 1').fetchone()
  healthy=views.worker_alive()
 except Exception: healthy=False
 return JSONResponse({'status':'ready' if healthy else 'unavailable'},status_code=200 if healthy else 503)

# Same-origin JSON interface for the Next.js client. Business rules remain in
# the existing handlers so both interfaces share authentication and CSRF checks.
@app.get('/api/session')
def session_api(request:Request):
 request.session.setdefault('csrf',secrets.token_urlsafe(32))
 return {'authenticated':valid_session(request),'csrf':request.session['csrf'],
         'google_login':security.google_enabled(),'password_login':security.password_enabled(),
         'error':request.session.pop('login_error','')}

@app.post('/api/login')
def login_api(request:Request,username:str=Form(),password:str=Form(),token:str=Form()):
 response=login(request,username,password,token)
 if response.status_code!=303: raise HTTPException(401,'Username or password is incorrect.')
 return {'location':'/'}

@app.post('/api/logout')
def logout_api(request:Request,token:str=Form()):
 signed_in(request);logout(request,token)
 return {'location':'/login'}

@app.get('/api/workspace')
def workspace_api(request:Request):
 signed_in(request)
 dash=views.dashboard()
 if dash['latest']: dash['latest'].pop('result',None)
 return {'jobs':store.recent(),'csrf':request.session['csrf'],'submission':str(uuid.uuid4()),'account':request.session['user'],'private_workspace':bool(tenancy.current.get()),
  'upload_mb':settings.MAX_UPLOAD_MB,'max_rows':settings.MAX_DATA_ROWS,'worker':views.worker_alive(),
  'dashboard':dash,'usage':quota.summary(),'readiness':readiness(),'operations':views.operations()}

@app.get('/api/reports/{id}')
def report_api(id:str,request:Request):
 signed_in(request);job=store.get(id)
 if not job: raise HTTPException(404,'Report not found.')
 return {**{k:job[k] for k in ('id','filename','status','created','error','email_status')},
  'result':json.loads(job['result']) if job['result'] else None}

@app.post('/api/uploads')
async def upload_api(request:Request,file:UploadFile=File(),token:str=Form(),submission:str=Form()):
 response=await upload(request,file,token,submission)
 return {'location':response.headers['location']}

@app.post('/api/reports/{id}/retry-email')
def retry_api(id:str,request:Request,token:str=Form()):
 response=retry_email(id,request,token)
 return {'location':response.headers['location']}

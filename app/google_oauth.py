"""Single-business OAuth connection. Refresh tokens live only in the ignored .env."""
import base64, hashlib, hmac, secrets, time
from pathlib import Path
from urllib.parse import urlencode, urlparse
import httpx
from dotenv import dotenv_values, set_key
from app.settings import ROOT, env
from app import store
SCOPE='https://www.googleapis.com/auth/gmail.send https://www.googleapis.com/auth/userinfo.email'
TOKEN_URL='https://oauth2.googleapis.com/token'
class OAuthError(ValueError): pass
class ReconnectRequired(OAuthError): pass

def credential_path():
 return Path(env('LEDGER_ENV_FILE')) if env('LEDGER_ENV_FILE') else ROOT/'.env'

def refresh_token():
 from app import tenancy
 if tenancy.current.get(): return tenancy.refresh_token()
 # Worker sees a newly connected account without a restart. Never put this value in sessions or logs.
 return dotenv_values(credential_path()).get('GOOGLE_REFRESH_TOKEN','') or env('GOOGLE_REFRESH_TOKEN')

def ready():
 return all(env(k) for k in ('GOOGLE_CLIENT_ID','GOOGLE_CLIENT_SECRET','GMAIL_ADDRESS')) and bool(refresh_token())

def redirect_uri():
 uri=env('GOOGLE_REDIRECT_URI','http://127.0.0.1:8000/auth/google/callback')
 parsed=urlparse(uri)
 if parsed.scheme!='https' and not (parsed.scheme=='http' and parsed.hostname in ('127.0.0.1','localhost')):
  raise OAuthError('OAuth callback requires HTTPS outside localhost.')
 return uri

def begin(binding):
 if not all(env(k) for k in ('GOOGLE_CLIENT_ID','GOOGLE_CLIENT_SECRET','GMAIL_ADDRESS')):
  raise OAuthError('Fill GOOGLE_CLIENT_ID, GOOGLE_CLIENT_SECRET and GMAIL_ADDRESS in .env, then restart.')
 uri=redirect_uri(); state=secrets.token_urlsafe(32); verifier=secrets.token_urlsafe(64)
 challenge=base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b'=').decode()
 with store.connect() as c:
  c.execute('DELETE FROM oauth_states WHERE created<?',(time.time()-600,))
  c.execute('INSERT INTO oauth_states VALUES(?,?,?,?)',(state,binding,verifier,time.time()))
 return 'https://accounts.google.com/o/oauth2/v2/auth?'+urlencode(dict(client_id=env('GOOGLE_CLIENT_ID'),redirect_uri=uri,response_type='code',scope=SCOPE,access_type='offline',prompt='consent',state=state,code_challenge=challenge,code_challenge_method='S256',login_hint=env('GMAIL_ADDRESS')))

def finish(state,binding,code):
 with store.connect() as c:
  c.execute('BEGIN IMMEDIATE')
  row=c.execute('SELECT * FROM oauth_states WHERE state=?',(state,)).fetchone()
  if not row or time.time()-row['created']>600 or not hmac.compare_digest(row['binding'],binding):
   raise OAuthError('Expired or invalid connection request. Start Connect Gmail again.')
  c.execute('DELETE FROM oauth_states WHERE state=?',(state,))
 try:
  response=httpx.post(TOKEN_URL,data=dict(client_id=env('GOOGLE_CLIENT_ID'),client_secret=env('GOOGLE_CLIENT_SECRET'),code=code,code_verifier=row['verifier'],redirect_uri=redirect_uri(),grant_type='authorization_code'),timeout=20)
  response.raise_for_status(); data=response.json()
  if not set(SCOPE.split()).issubset(set(data.get('scope','').split())): raise OAuthError('Required sending permission was not granted.')
  identity=httpx.get('https://www.googleapis.com/oauth2/v2/userinfo',headers={'Authorization':'Bearer '+data['access_token']},timeout=20)
  identity.raise_for_status(); account=identity.json()
  if not account.get('verified_email') or account.get('email','').lower()!=env('GMAIL_ADDRESS').lower(): raise OAuthError('Connected account does not match GMAIL_ADDRESS. Choose the configured account.')
  from app import tenancy
  workspace=tenancy.current.get()
  if workspace and account.get('id')!=workspace['subject']: raise OAuthError('Connect the same Google account you used to sign in.')
  if not data.get('refresh_token'): raise OAuthError('Google did not provide offline access. Connect again and grant permission.')
  if workspace:
   tenancy.save_refresh_token(data['refresh_token'])
   return
  set_key(str(credential_path()),'GOOGLE_REFRESH_TOKEN',data['refresh_token'])
  # Update this process as well, including when an old token was loaded at startup.
  import os; os.environ['GOOGLE_REFRESH_TOKEN']=data['refresh_token']
 except OAuthError: raise
 except Exception: raise OAuthError('Google connection failed. Check credentials, callback URL and network, then reconnect.')

def access_token():
 try:
  response=httpx.post(TOKEN_URL,data=dict(client_id=env('GOOGLE_CLIENT_ID'),client_secret=env('GOOGLE_CLIENT_SECRET'),refresh_token=refresh_token(),grant_type='refresh_token'),timeout=20)
  if response.status_code in (400,401): raise ReconnectRequired('Gmail authorization rejected. Reconnect the Google account.')
  response.raise_for_status(); return response.json()['access_token']
 except ReconnectRequired: raise
 except Exception: raise OAuthError('Google token service temporarily unavailable. No email was sent.')

def send_api(message):
 try: token=access_token()
 except ReconnectRequired: return 'needs_reconnect',None
 except OAuthError: return 'failed',None
 try:
  response=httpx.post('https://gmail.googleapis.com/gmail/v1/users/me/messages/send',headers={'Authorization':'Bearer '+token},json={'raw':base64.urlsafe_b64encode(message.as_bytes()).decode()},timeout=30)
  if response.status_code==401: return 'needs_reconnect',None
  if response.status_code>=500: return 'uncertain',None
  if response.status_code>=400: return 'failed',None
  return 'accepted',response.json()['id']
 except Exception: return 'uncertain',None

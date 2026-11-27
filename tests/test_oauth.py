import json, time
from urllib.parse import urlparse, parse_qs
import pytest
from app import google_oauth as oauth, store
from app.services import send
from fastapi.testclient import TestClient
from app.main import app
from tests.test_web import login,token

@pytest.fixture
def oauth_config(monkeypatch,tmp_path):
 monkeypatch.setattr(oauth,'ROOT',tmp_path)
 (tmp_path/'.env').write_text('GOOGLE_REFRESH_TOKEN=old-token\n')
 for k,v in {'GOOGLE_CLIENT_ID':'client','GOOGLE_CLIENT_SECRET':'secret','GMAIL_ADDRESS':'sender@gmail.com','GMAIL_AUTH_MODE':'oauth','GOOGLE_REDIRECT_URI':'http://127.0.0.1:8000/auth/google/callback'}.items(): monkeypatch.setenv(k,v)
 return tmp_path

def test_state_binding_single_use_and_pkce(oauth_config,monkeypatch):
 url=oauth.begin('session'); params=parse_qs(urlparse(url).query)
 assert params['code_challenge_method']==['S256'] and params['access_type']==['offline']
 assert 'gmail.readonly' not in params['scope'][0] and 'calendar' not in params['scope'][0]
 state=params['state'][0]
 with pytest.raises(oauth.OAuthError): oauth.finish(state,'wrong-session','code')
 class Response:
  def raise_for_status(self): pass
  def json(self): return {'access_token':'access','refresh_token':'new-token','scope':oauth.SCOPE}
 monkeypatch.setattr(oauth.httpx,'post',lambda *a,**kw:Response())
 class Identity(Response):
  def json(self): return {'email':'sender@gmail.com','verified_email':True}
 monkeypatch.setattr(oauth.httpx,'get',lambda *a,**kw:Identity())
 oauth.finish(state,'session','code')
 assert oauth.refresh_token()=='new-token'
 with pytest.raises(oauth.OAuthError): oauth.finish(state,'session','code')

def test_wrong_account_does_not_replace_token(oauth_config,monkeypatch):
 state=parse_qs(urlparse(oauth.begin('session')).query)['state'][0]
 class Response:
  def raise_for_status(self): pass
  def json(self): return {'access_token':'access','refresh_token':'wrong-token','scope':oauth.SCOPE}
 class Identity(Response):
  def json(self): return {'email':'someone-else@gmail.com','verified_email':True}
 monkeypatch.setattr(oauth.httpx,'post',lambda *a,**kw:Response());monkeypatch.setattr(oauth.httpx,'get',lambda *a,**kw:Identity())
 with pytest.raises(oauth.OAuthError,match='does not match'): oauth.finish(state,'session','code')
 assert oauth.refresh_token()=='old-token'

@pytest.mark.parametrize('mode,expected',[('revoked','needs_reconnect'),('timeout','uncertain'),('server','uncertain'),('reject','failed'),('ok','accepted')])
def test_api_send_outcomes(oauth_config,monkeypatch,mode,expected):
 def access():
  if mode=='revoked': raise oauth.ReconnectRequired('revoked')
  return 'access'
 monkeypatch.setattr(oauth,'access_token',access)
 class Response:
  status_code=503 if mode=='server' else 403 if mode=='reject' else 200
  def json(self): return {'id':'gmail-message'}
 def post(*a,**kw):
  if mode=='timeout': raise TimeoutError()
  assert 'raw' in kw['json']; return Response()
 monkeypatch.setattr(oauth.httpx,'post',post)
 body={'to':['recipient@example.com'],'subject':'Report','text':'Text','html':'<p>Text</p>'}
 assert send(body,'job')[0]==expected

def test_expired_state(oauth_config):
 state=parse_qs(urlparse(oauth.begin('session')).query)['state'][0]
 with store.connect() as c: c.execute('UPDATE oauth_states SET created=? WHERE state=?',(time.time()-601,state))
 with pytest.raises(oauth.OAuthError): oauth.finish(state,'session','code')

def test_oauth_routes_require_login_and_csrf(oauth_config):
 with TestClient(app) as client:
  assert client.get('/auth/google/callback?state=x&code=y').status_code==401
  r=login(client)
  assert client.post('/auth/google/connect',data={'token':'bad'}).status_code==403
  r=client.post('/auth/google/connect',data={'token':token(r.text)},follow_redirects=False)
  assert r.status_code==303 and r.headers['location'].startswith('https://accounts.google.com/')

def test_readiness_does_not_expose_secrets(oauth_config):
 with TestClient(app) as client:
  assert client.get('/api/readiness').status_code==401
  login(client); r=client.get('/api/readiness')
  assert r.status_code==200
  assert 'old-token' not in r.text and 'secret' not in r.text


def test_token_network_failure_is_safe_to_retry(oauth_config,monkeypatch):
 def offline(): raise oauth.OAuthError('offline')
 monkeypatch.setattr(oauth,'access_token',offline)
 from email.message import EmailMessage
 assert oauth.send_api(EmailMessage())==('failed',None)


def test_missing_consent_has_actionable_message(monkeypatch):
 from app.services import email_setup_issue
 monkeypatch.setenv('GMAIL_AUTH_MODE','oauth')
 for key in ('GOOGLE_CLIENT_ID','GOOGLE_CLIENT_SECRET','GMAIL_ADDRESS','REPORT_RECIPIENT_EMAIL'): monkeypatch.setenv(key,'test@example.com')
 monkeypatch.setattr(oauth,'refresh_token',lambda:'')
 assert 'Connect / reconnect Gmail' in email_setup_issue()

def test_retry_blocked_before_google_consent(monkeypatch):
 monkeypatch.setenv('GMAIL_AUTH_MODE','oauth')
 for key in ('GOOGLE_CLIENT_ID','GOOGLE_CLIENT_SECRET','GMAIL_ADDRESS','REPORT_RECIPIENT_EMAIL'): monkeypatch.setenv(key,'test@example.com')
 monkeypatch.setattr(oauth,'refresh_token',lambda:'')
 with TestClient(app) as c:
  r=login(c)
  r=c.post('/jobs/any-id/retry-email',data={'token':token(r.text)})
  assert r.status_code==409 and 'Connect / reconnect Gmail' in r.text

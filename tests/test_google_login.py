import json
import time
import uuid
from urllib.parse import parse_qs, urlparse

import pytest
from fastapi.testclient import TestClient
from google.auth import crypt, jwt
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa

from app import google_login as oauth, security, store, tenancy, worker, quota
from app.main import app
from tools.create_sample import create


@pytest.fixture
def google_config(monkeypatch):
    monkeypatch.setenv('SESSION_SECRET',uuid.uuid4().hex+'-test-secret')
    for key, value in {'GOOGLE_CLIENT_ID':'test-client', 'GOOGLE_CLIENT_SECRET':'test-secret',
                       'GOOGLE_LOGIN_REDIRECT_URI':'http://127.0.0.1:3000/auth/google/callback',
                       'GOOGLE_LOGIN_ALLOWED_EMAILS':'', 'APP_LOGIN_MODE':'both'}.items():
        monkeypatch.setenv(key, value)


def start(client, **data):
    token = client.get('/api/session').json()['csrf']
    response = client.post('/auth/google/login', data={'token':token, **data}, follow_redirects=False)
    assert response.status_code == 303
    return parse_qs(urlparse(response.headers['location']).query)


def mock_identity(monkeypatch, params, subject, email):
    class Response:
        def raise_for_status(self): pass
        def json(self): return {'id_token':'signed-token'}
    monkeypatch.setattr(oauth.httpx, 'post', lambda *a, **kw: Response())
    monkeypatch.setattr(oauth.id_token, 'verify_oauth2_token', lambda *args: {
        'sub':subject, 'email':email, 'email_verified':True, 'nonce':params['nonce'][0],
    })


def google_signin(client, monkeypatch, subject, email):
    params = start(client, remember='true')
    mock_identity(monkeypatch, params, subject, email)
    response = client.get('/auth/google/callback', params={'state':params['state'][0], 'code':'one-use-code'}, follow_redirects=False)
    assert response.status_code == 303 and response.headers['location'] == '/'
    return client.get('/api/workspace').json()


def test_identity_flow_scopes_csrf_and_single_use(google_config, monkeypatch):
    with TestClient(app) as client:
        assert client.post('/auth/google/login', data={'token':'bad'}).status_code == 403
        params = start(client)
        assert set(params['scope'][0].split()) == {'openid','email'}
        assert params['prompt'] == ['select_account']
        assert params['code_challenge_method'] == ['S256']
        assert 'access_type' not in params
        mock_identity(monkeypatch, params, 'flow-user', 'flow@gmail.com')
        with pytest.raises(oauth.LoginError): oauth.finish(params['state'][0], 'wrong-browser', 'code')
        response = client.get('/auth/google/callback', params={'state':params['state'][0], 'code':'code'}, follow_redirects=False)
        assert response.headers['location'] == '/'
        assert client.get('/api/workspace').json()['account'] == 'flow@gmail.com'
        with pytest.raises(oauth.LoginError): oauth.finish(params['state'][0], 'wrong-browser', 'code')


@pytest.mark.parametrize('problem',['expired_state','wrong_nonce','unverified','disallowed','network','cancelled'])
def test_failed_login_never_authenticates(google_config, monkeypatch, problem):
    with TestClient(app) as client:
        params = start(client)
        mock_identity(monkeypatch, params, 'blocked-user', 'blocked@gmail.com')
        if problem == 'expired_state':
            with store.global_connect() as c: c.execute('UPDATE google_login_states SET created=? WHERE state=?', (time.time()-601,params['state'][0]))
        if problem in ('wrong_nonce','unverified'):
            monkeypatch.setattr(oauth.id_token,'verify_oauth2_token',lambda *a: {'sub':'blocked-user','email':'blocked@gmail.com','email_verified':problem!='unverified','nonce':'bad' if problem=='wrong_nonce' else params['nonce'][0]})
        if problem == 'disallowed': monkeypatch.setenv('GOOGLE_LOGIN_ALLOWED_EMAILS','someoneelse@gmail.com')
        if problem == 'network':
            def offline(*a, **kw): raise TimeoutError('internal-sensitive-message')
            monkeypatch.setattr(oauth.httpx,'post',offline)
        response = client.get('/auth/google/login/callback', params={'state':params['state'][0],'code':'code','error':'access_denied' if problem=='cancelled' else ''}, follow_redirects=False)
        assert response.headers['location'] == '/login'
        session = client.get('/api/session').json()
        assert not session['authenticated'] and session['error']
        assert 'internal-sensitive-message' not in session['error']
        assert client.get('/api/workspace').status_code == 401


@pytest.mark.parametrize('problem',['valid','audience','issuer','expired','signature'])
def test_real_token_verifier(google_config, monkeypatch, problem):
    """Exercise Google's verifier with signed local tokens, without network calls."""
    private = rsa.generate_private_key(public_exponent=65537,key_size=2048)
    pem = private.private_bytes(serialization.Encoding.PEM,serialization.PrivateFormat.PKCS8,serialization.NoEncryption())
    public = private.public_key().public_bytes(serialization.Encoding.PEM,serialization.PublicFormat.SubjectPublicKeyInfo).decode()
    class Certificates:
        status=200
        data=json.dumps({'test-key':public}).encode()
    monkeypatch.setattr(oauth,'TimedRequest',lambda:lambda *a,**kw:Certificates())
    params=parse_qs(urlparse(oauth.begin('browser')).query)
    claims={'iss':'https://accounts.google.com','aud':'test-client','sub':'verified-local-user',
            'email':'verified@gmail.com','email_verified':True,'nonce':params['nonce'][0],
            'iat':int(time.time())-60,'exp':int(time.time())+600}
    if problem=='audience': claims['aud']='other-client'
    if problem=='issuer': claims['iss']='https://evil.example'
    if problem=='expired': claims.update(iat=int(time.time())-1200,exp=int(time.time())-600)
    signed=jwt.encode(crypt.RSASigner.from_string(pem,key_id='test-key'),claims).decode()
    if problem=='signature': signed=signed.rsplit('.',1)[0]+'.invalid-signature'
    class Token:
        def raise_for_status(self): pass
        def json(self): return {'id_token':signed}
    monkeypatch.setattr(oauth.httpx,'post',lambda *a,**kw:Token())
    if problem=='valid': assert oauth.finish(params['state'][0],'browser','code')[:2]==('verified@gmail.com','verified-local-user')
    else:
        with pytest.raises(oauth.LoginError): oauth.finish(params['state'][0],'browser','code')


def test_two_accounts_isolate_uploads_reports_usage_and_tokens(google_config, monkeypatch, tmp_path):
    with TestClient(app) as alice, TestClient(app) as bob:
        a=google_signin(alice,monkeypatch,'alice-subject','alice@gmail.com')
        b=google_signin(bob,monkeypatch,'bob-subject','bob@gmail.com')
        workbook=tmp_path/'private-sales.xlsx';create(workbook)
        response=alice.post('/api/uploads',data={'token':a['csrf'],'submission':str(uuid.uuid4())},files={'file':('alice-private-sales.xlsx',workbook.read_bytes())})
        job_id=response.json()['location'].split('/')[-1]
        account=tenancy.account_for('alice-subject')
        with tenancy.use(account):
            assert (tenancy.uploads()/(job_id+'.xlsx')).exists()
            tenancy.save_refresh_token('alice-secret')
            assert 'alice-secret' not in (tenancy.directory()/'.env').read_text()
            assert tenancy.refresh_token()=='alice-secret'
            reservation=quota.reserve('private-model',1)
            quota.record(reservation,'succeeded')
            # No external provider calls: worker still calculates and completes.
            monkeypatch.setattr(worker,'email_configured',lambda:False)
            assert worker.tick()
            assert store.get(job_id)['status']=='complete'
            assert not (tenancy.uploads()/(job_id+'.xlsx')).exists()
        assert alice.get('/api/reports/'+job_id).status_code==200
        assert bob.get('/api/reports/'+job_id).status_code==404
        assert bob.get('/jobs/'+job_id+'/report').status_code==404
        assert bob.get('/api/jobs/'+job_id).status_code==404
        assert bob.post('/api/reports/'+job_id+'/retry-email',data={'token':b['csrf']}).status_code in (404,409)
        assert 'alice-private-sales.xlsx' not in bob.get('/api/workspace').text
        assert 'private-model' not in bob.get('/api/usage').text
        assert alice.get('/api/usage').json()['monthly_requests']>=1
        with tenancy.use(tenancy.account_for('bob-subject')):
            assert tenancy.refresh_token()==''
            assert not security.recipients_allowed(['alice@gmail.com'])
            assert security.recipients_allowed(['bob@gmail.com'])
        # Direct backend pages enforce the same workspace context.
        assert 'alice-private-sales.xlsx' not in bob.get('/').text


def test_expiry_and_logout(google_config,monkeypatch):
    session={};security.establish_session(session,'user',remember=True)
    assert 604790 < session['expires']-time.time() <= 604800
    session['expires']=time.time()-1
    assert not security.session_valid(session)
    with TestClient(app) as client:
        data=google_signin(client,monkeypatch,'logout-subject','logout@gmail.com')
        assert client.post('/api/logout',data={'token':data['csrf']}).status_code==200
        assert client.get('/api/workspace').status_code==401


def test_google_only_rejects_password_and_open_redirect(google_config,monkeypatch):
    monkeypatch.setenv('APP_LOGIN_MODE','google')
    with TestClient(app) as client:
        token=client.get('/api/session').json()['csrf']
        assert client.post('/api/login',data={'token':token,'username':'admin','password':'test-password'}).status_code==403
        params=start(client,next_path='https://evil.example/')
        mock_identity(monkeypatch,params,'redirect-subject','redirect@gmail.com')
        response=client.get('/auth/google/callback',params={'state':params['state'][0],'code':'code'},follow_redirects=False)
        assert response.headers['location']=='/'


def test_callback_returns_to_frontend_report(google_config,monkeypatch):
    monkeypatch.setenv('APP_PUBLIC_URL','http://127.0.0.1:3000')
    destination='/jobs/'+str(uuid.uuid4())
    with TestClient(app) as client:
        params=start(client,next_path=destination)
        mock_identity(monkeypatch,params,'email-link-user','email-link@gmail.com')
        response=client.get('/auth/google/callback',params={'state':params['state'][0],'code':'code'},follow_redirects=False)
        assert response.headers['location']=='http://127.0.0.1:3000'+destination


def test_shared_provider_budget_cannot_be_bypassed(google_config,monkeypatch):
    monkeypatch.setattr(quota,'periods',lambda:('2098-01-01','2098-01'))
    monkeypatch.setattr(quota.settings,'AI_DAILY_REQUEST_LIMIT',1)
    first=tenancy.register('budget-one','one@gmail.com');second=tenancy.register('budget-two','two@gmail.com')
    with tenancy.use(first): quota.reserve('model',1)
    with tenancy.use(second):
        with pytest.raises(quota.QuotaExceeded): quota.reserve('model',1)
        assert quota.summary()['daily_requests']==0


def test_isolated_worker_child_keeps_workspace(google_config,tmp_path):
    account=tenancy.register('spawn-worker-user','spawn@gmail.com')
    source=tmp_path/'sample.xlsx';create(source)
    with TestClient(app) as client:
        pass
    with tenancy.use(account):
        job_id=str(uuid.uuid4())
        (tenancy.uploads()/(job_id+'.xlsx')).write_bytes(source.read_bytes())
        with store.connect() as c:
            c.execute('INSERT INTO jobs(id,submission,filename,status,created,updated) VALUES(?,?,?,?,?,?)',
                      (job_id,str(uuid.uuid4()),'spawn-private.xlsx','queued',time.time(),time.time()))
        assert worker.tick(isolate=True)
        job=store.get(job_id)
        assert job['status']=='complete' and job['email_status']=='not_configured'
    assert store.get(job_id) is None


def test_private_backup_and_restore(google_config,tmp_path,monkeypatch):
    import sqlite3
    from tools.backup import create_all_backups
    monkeypatch.setenv('BACKUP_DIR',str(tmp_path/'backups'))
    account=tenancy.register('backup-private-user','backup@gmail.com')
    with tenancy.use(account):
        tenancy.save_refresh_token('private-backup-token')
        with store.connect() as c: c.execute('INSERT INTO events VALUES(?,?)',('private-marker',time.time()))
    outputs=create_all_backups()
    private=[path for path in outputs if account['key'] in str(path)][0]
    with sqlite3.connect(private) as c: assert c.execute('SELECT id FROM events').fetchone()[0]=='private-marker'
    assert 'private-backup-token' not in (private.parent/'.env').read_text()
    restored=tmp_path/'restored.sqlite3'
    with sqlite3.connect(private) as source:
        with sqlite3.connect(restored) as destination: source.backup(destination)
    with sqlite3.connect(restored) as c: assert c.execute('PRAGMA integrity_check').fetchone()[0]=='ok'


def test_gmail_token_and_identity_remain_private(google_config,monkeypatch):
    from app import google_oauth
    account=tenancy.register('gmail-private-user','private@gmail.com')
    monkeypatch.setenv('GOOGLE_REFRESH_TOKEN','legacy-token-must-not-be-used')
    monkeypatch.setenv('GOOGLE_REDIRECT_URI','http://127.0.0.1:3000/auth/google/callback')
    class Token:
        def raise_for_status(self): pass
        def json(self): return {'access_token':'access','refresh_token':'private-new-token','scope':google_oauth.SCOPE}
    class Identity(Token):
        def json(self): return {'id':'wrong-subject','email':'private@gmail.com','verified_email':True}
    monkeypatch.setattr(google_oauth.httpx,'post',lambda *a,**kw:Token())
    monkeypatch.setattr(google_oauth.httpx,'get',lambda *a,**kw:Identity())
    with tenancy.use(account):
        assert google_oauth.refresh_token()==''
        state=parse_qs(urlparse(google_oauth.begin('bound-session')).query)['state'][0]
        with pytest.raises(google_oauth.OAuthError): google_oauth.finish(state,'bound-session','code')
        assert google_oauth.refresh_token()==''
        monkeypatch.setattr(Identity,'json',lambda self:{'id':'gmail-private-user','email':'private@gmail.com','verified_email':True})
        state=parse_qs(urlparse(google_oauth.begin('bound-session')).query)['state'][0]
        google_oauth.finish(state,'bound-session','code')
        assert google_oauth.refresh_token()=='private-new-token'
    assert google_oauth.env('GOOGLE_REFRESH_TOKEN')=='legacy-token-must-not-be-used'

import uuid
from fastapi.testclient import TestClient
from app.main import app
from tools.create_sample import create

def sign_in(client):
    csrf = client.get('/api/session').json()['csrf']
    response = client.post('/api/login', data={'username':'admin','password':'test-password','token':csrf})
    assert response.json() == {'location':'/'}
    return client.get('/api/workspace').json()

def test_session_api_and_security():
    with TestClient(app) as client:
        assert client.get('/api/workspace').status_code == 401
        assert client.get('/api/reports/missing').status_code == 401
        assert client.post('/api/uploads', content=b'invalid').status_code == 401
        token = client.get('/api/session').json()['csrf']
        assert client.post('/api/login', data={'username':'admin','password':'wrong','token':token}).status_code == 401
        data = sign_in(client)
        assert 'email_payload' not in str(data)
        assert client.post('/api/logout', data={'token':'wrong'}).status_code == 403
        assert client.post('/api/logout', data={'token':data['csrf']}).json()['location'] == '/login'
        assert client.get('/api/workspace').status_code == 401

def test_api_upload_idempotency_and_body_cap(tmp_path, monkeypatch):
    from app import settings
    with TestClient(app) as client:
        data = sign_in(client)
        path = tmp_path/'sample.xlsx'
        create(path)
        fields = {'token':data['csrf'],'submission':str(uuid.uuid4())}
        files = {'file':('sample.xlsx',path.read_bytes())}
        assert client.post('/api/uploads', data={**fields,'token':'bad'}, files=files).status_code == 403
        response = client.post('/api/uploads', data=fields, files=files)
        assert response.status_code == 200
        assert client.post('/api/uploads', data=fields, files=files).json() == response.json()
        job_id = response.json()['location'].split('/')[-1]
        job = client.get('/api/reports/'+job_id).json()
        assert job['filename'] == 'sample.xlsx' and job['status'] == 'queued'
        assert 'email_payload' not in job and 'profile' not in job
        assert client.post('/api/reports/'+job_id+'/retry-email',data={'token':'bad'}).status_code == 403
        monkeypatch.setattr(settings,'MAX_UPLOAD_MB',1)
        assert client.post('/api/uploads',content=b'x'*(3*1024*1024+1)).status_code == 413

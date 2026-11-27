import re
from fastapi.testclient import TestClient
from app.main import app
from tools.create_sample import create

def token(html): return re.search(r'name="token" value="([^"]+)"',html).group(1)
def login(c):
 r=c.get('/login'); return c.post('/login',data={'username':'admin','password':'test-password','token':token(r.text)})
def test_access_and_upload(tmp_path):
 with TestClient(app) as c:
  assert c.get('/api/jobs/nope').status_code==401
  assert c.get('/jobs/nope/report').status_code==401
  r=login(c); assert r.status_code==200
  assert c.post('/jobs',data={'token':'wrong','submission':'bad'},files={'file':('a.xlsx',b'x')}).status_code==403
  p=tmp_path/'sample.xlsx'; create(p)
  submission=re.search(r'name="submission" value="([^"]+)"',r.text).group(1)
  data={'token':token(r.text),'submission':submission}
  r=c.post('/jobs',data=data,files={'file':('sample.xlsx',p.read_bytes())})
  assert r.status_code==200 and 'queued' in r.text
  url=r.url
  r=c.post('/jobs',data=data,files={'file':('sample.xlsx',p.read_bytes())})
  assert r.url==url
  assert c.get('/static/style.css').status_code==200

def test_upload_limits_and_extension(monkeypatch):
 from app import settings
 monkeypatch.setattr(settings,"MAX_UPLOAD_MB",1)
 with TestClient(app) as c:
  r=login(c); data={'token':token(r.text),'submission':re.search(r'name="submission" value="([^"]+)"',r.text).group(1)}
  assert c.post('/jobs',data=data,files={'file':('bad.xls',b'x')}).status_code==400
  assert c.post('/jobs',data=data,files={'file':('big.xlsx',b'x'*(1024*1024+1))}).status_code==413



def test_request_body_cap_before_parsing(monkeypatch):
 from app import settings
 monkeypatch.setattr(settings,"MAX_UPLOAD_MB",1)
 with TestClient(app) as c:
  login(c)
  assert c.post('/jobs',content=b'x'*(3*1024*1024+1),headers={'content-type':'application/octet-stream'}).status_code==413

def test_queued_job_has_input_snapshot(tmp_path):
 from app import store
 with TestClient(app) as c:
  r=login(c); data={'token':token(r.text),'submission':re.search(r'name="submission" value="([^"]+)"',r.text).group(1)}
  p=tmp_path/'sample.xlsx';create(p)
  r=c.post('/jobs',data=data,files={'file':('sample.xlsx',p.read_bytes())})
  id=str(r.url).split('/')[-1];job=store.get(id)
  assert job['profile'] and job['currency']=='USD' and len(job['source_hash'])==64


def test_upload_above_old_limit_is_accepted(tmp_path):
 import zipfile
 from app import settings
 p=tmp_path/'larger.xlsx';create(p)
 with zipfile.ZipFile(p,'a',compression=zipfile.ZIP_STORED) as z: z.writestr('padding.bin',b'x'*(11*1024*1024))
 with TestClient(app) as c:
  r=login(c)
  assert '50 MB' in r.text and '500,000 rows' in r.text
  data={'token':token(r.text),'submission':re.search(r'name="submission" value="([^"]+)"',r.text).group(1)}
  r=c.post('/jobs',data=data,files={'file':('larger.xlsx',p.read_bytes())})
  assert r.status_code==200 and 'queued' in r.text

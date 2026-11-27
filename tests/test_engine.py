from decimal import Decimal
import json, time, uuid
import pytest
from openpyxl import load_workbook
from tools.create_sample import create
from tools.analyze_sales import analyze, ValidationError
from app.services import narrate, render_report
from app import store
from app.settings import UPLOADS
from app.worker import tick,recover,cleanup
@pytest.fixture
def workbook(tmp_path):
 p=tmp_path/'sales.xlsx'; create(p); return p

def test_known_totals(workbook):
 r=analyze(workbook)
 assert r['metrics']=={'revenue':'430.00','cost':'290.00','profit':'140.00','units':'95.00','margin_percent':'32.56','average_order_value':'107.50'}
 assert r['rows']==4 and len(r['months'])==2
 assert r['ai_status']=='unavailable'

def test_missing_column(workbook):
 w=load_workbook(workbook); w['Sales']['C1']='Unknown'; w.save(workbook)
 with pytest.raises(ValidationError,match='Missing column'): analyze(workbook)

@pytest.mark.parametrize('cell,value',[('A2','31/99/2026'),('C2','oops'),('D2',None),('B2',''),('C2','=1+2')])
def test_invalid_cells(workbook,cell,value):
 w=load_workbook(workbook); w['Sales'][cell]=value; w.save(workbook)
 with pytest.raises(ValidationError): analyze(workbook)

def test_zero_revenue_and_duplicates(workbook):
 w=load_workbook(workbook); s=w['Sales']
 for row in range(2,6): s.cell(row,3,0)
 s.append([c.value for c in s[2]]); w.save(workbook)
 r=analyze(workbook)
 assert r['metrics']['margin_percent'] is None
 assert any('duplicate' in x for x in r['warnings'])
 assert r['rows']==5

def test_optional_columns(workbook):
 w=load_workbook(workbook); w['Sales'].delete_cols(5,2); w.save(workbook)
 r=analyze(workbook)
 assert r['metrics']['average_order_value'] is None and 'units' not in r['metrics']

def test_html_escaped(workbook):
 w=load_workbook(workbook); w['Sales']['B2']='<script>alert(1)</script>'; w.save(workbook)
 html=render_report({'filename':'<img src=x>'},analyze(workbook))
 assert '<script>' not in html and '&lt;script&gt;' in html

def test_worker_and_recovery(workbook):
 id=str(uuid.uuid4()); (UPLOADS/(id+'.xlsx')).write_bytes(workbook.read_bytes())
 with store.connect() as c: c.execute('INSERT INTO jobs(id,submission,filename,status,created,updated) VALUES(?,?,?,?,?,?)',(id,id,'sales.xlsx','writing',time.time(),time.time()))
 recover(); assert store.get(id)['status']=='queued'
 assert tick(); job=store.get(id)
 assert job['status']=='complete' and job['email_status']=='not_configured'
 assert json.loads(job['result'])['metrics']['profit']=='140.00'
 assert not (UPLOADS/(id+'.xlsx')).exists()

def test_ai_failure_fallback(workbook,monkeypatch):
 monkeypatch.setenv('GROQ_API_KEY','fake')
 def fail(*a,**k): raise RuntimeError('offline')
 monkeypatch.setattr('app.services.httpx.post',fail)
 assert narrate(analyze(workbook))['ai_status']=='unavailable'

def test_invalid_ai_reference(workbook,monkeypatch):
 monkeypatch.setenv('GROQ_API_KEY','fake')
 class Reply:
  def raise_for_status(self): pass
  def json(self): return {'choices':[{'message':{'content':json.dumps({'insights':[{'metric':'invented','text':'Incorrect'}]})}}]}
 monkeypatch.setattr('app.services.httpx.post',lambda *a,**k:Reply())
 assert narrate(analyze(workbook))['ai_status']=='unavailable'


def test_complete_period_comparison(workbook):
 from app.settings import ROOT
 profile=json.loads((ROOT/'config/sales.json').read_text()); profile['complete_months']=['2026-01','2026-02']
 r=analyze(workbook,profile)
 assert any('86.67%' in x for x in r['observations'])

def test_invalid_archive(tmp_path):
 p=tmp_path/'bad.xlsx'; p.write_bytes(b'not excel')
 with pytest.raises(ValidationError,match='readable'): analyze(p)

def test_empty_data(workbook):
 w=load_workbook(workbook); w['Sales'].delete_rows(2,10); w.save(workbook)
 with pytest.raises(ValidationError,match='No data'): analyze(workbook)

def test_interrupted_send_is_uncertain():
 id=str(uuid.uuid4())
 with store.connect() as c: c.execute('INSERT INTO jobs(id,submission,filename,status,created,updated) VALUES(?,?,?,?,?,?)',(id,id,'send.xlsx','sending',time.time(),time.time()))
 recover()
 assert store.get(id)['email_status']=='uncertain' and store.get(id)['status']=='complete'

def test_retention():
 id=str(uuid.uuid4())
 with store.connect() as c: c.execute('INSERT INTO jobs(id,submission,filename,status,created,updated) VALUES(?,?,?,?,?,?)',(id,id,'old.xlsx','complete',time.time()-31*86400,time.time()))
 cleanup(); assert store.get(id) is None

def test_delivery_retry_preserves_payload(workbook,monkeypatch):
 from app.worker import deliver
 for key in ('GMAIL_ADDRESS','GMAIL_APP_PASSWORD','REPORT_RECIPIENT_EMAIL'): monkeypatch.setenv(key,'test@example.com')
 seen=[]
 def fake(body,id): seen.append((body,id)); return ('failed',None)
 monkeypatch.setattr('app.worker.send',fake)
 id=str(uuid.uuid4())
 with store.connect() as c: c.execute('INSERT INTO jobs(id,submission,filename,status,created,updated) VALUES(?,?,?,?,?,?)',(id,id,'sales.xlsx','writing',time.time(),time.time()))
 result=analyze(workbook)
 deliver(store.get(id),result)
 monkeypatch.setenv('REPORT_RECIPIENT_EMAIL','recipient@example.com')
 deliver(store.get(id),result)
 assert seen[0]==seen[1]
 assert store.get(id)['email_status']=='failed'



def test_connection_closed():
 import sqlite3
 with store.connect() as c: c.execute('SELECT 1')
 with pytest.raises(sqlite3.ProgrammingError): c.execute('SELECT 1')

def test_tampered_upload_is_blocked(workbook):
 from app.worker import process
 id=str(uuid.uuid4()); (UPLOADS/(id+'.xlsx')).write_bytes(workbook.read_bytes())
 with store.connect() as c: c.execute('INSERT INTO jobs(id,submission,filename,status,created,updated,source_hash) VALUES(?,?,?,?,?,?,?)',(id,id,'sales.xlsx','queued',time.time(),time.time(),'wrong'))
 process(store.get(id))
 assert store.get(id)['status']=='failed' and 'changed' in store.get(id)['error']


def test_configurable_row_boundary(workbook,monkeypatch):
 from app import settings
 monkeypatch.setattr(settings,'MAX_DATA_ROWS',4)
 assert analyze(workbook)['rows']==4
 monkeypatch.setattr(settings,'MAX_DATA_ROWS',3)
 with pytest.raises(ValidationError,match='Maximum 3 data rows'): analyze(workbook)

def test_configurable_expanded_limit(workbook,monkeypatch):
 import zipfile
 from app import settings
 with zipfile.ZipFile(workbook,'a',compression=zipfile.ZIP_DEFLATED) as z: z.writestr('padding.bin',b'x'*(1024*1024))
 monkeypatch.setattr(settings,'MAX_EXPANDED_MB',1)
 with pytest.raises(ValidationError,match='expands beyond 1 MB'): analyze(workbook)
 monkeypatch.setattr(settings,'MAX_EXPANDED_MB',2)
 assert analyze(workbook)['rows']==4

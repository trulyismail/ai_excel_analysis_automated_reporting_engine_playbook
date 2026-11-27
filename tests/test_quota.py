import json
from concurrent.futures import ThreadPoolExecutor
import pytest
from app import quota,settings,store
from app.services import narrate
from fastapi.testclient import TestClient
from app.main import app
from tests.test_web import login

@pytest.fixture(autouse=True)
def budget(monkeypatch):
 monkeypatch.setattr(quota,'periods',lambda:('2099-01-01','2099-01'))
 monkeypatch.setattr(settings,'AI_DAILY_REQUEST_LIMIT',10)
 monkeypatch.setattr(settings,'AI_MONTHLY_REQUEST_LIMIT',20)
 monkeypatch.setattr(settings,'AI_MONTHLY_TOKEN_LIMIT',100000)
 with store.connect() as c:c.execute("DELETE FROM ai_usage WHERE month='2099-01'")
 yield
 with store.connect() as c:c.execute("DELETE FROM ai_usage WHERE month='2099-01'")

def test_atomic_daily_budget(monkeypatch):
 monkeypatch.setattr(settings,'AI_DAILY_REQUEST_LIMIT',3)
 def take(_):
  try:quota.reserve('model',100);return True
  except quota.QuotaExceeded:return False
 with ThreadPoolExecutor(max_workers=8) as pool: results=list(pool.map(take,range(8)))
 assert sum(results)==3 and quota.summary()['daily_requests']==3

def test_token_limit_reserves_before_call(monkeypatch):
 monkeypatch.setattr(settings,'AI_MONTHLY_TOKEN_LIMIT',150)
 quota.reserve('model',100)
 with pytest.raises(quota.QuotaExceeded,match='token'):quota.reserve('model',51)
 assert quota.summary()['accounted_tokens']==100

def test_monthly_limit(monkeypatch):
 monkeypatch.setattr(settings,'AI_MONTHLY_REQUEST_LIMIT',1)
 quota.reserve('model',100)
 monkeypatch.setattr(quota,'periods',lambda:('2099-01-02','2099-01'))
 with pytest.raises(quota.QuotaExceeded,match='Monthly AI request'):quota.reserve('model',1)

def test_record_actual_and_provider_headers():
 id=quota.reserve('model',200)
 class Response:
  headers={'x-ratelimit-remaining-tokens':'8000','authorization':'must-not-store'}
  def json(self):return {'usage':{'total_tokens':123}}
 quota.record(id,'succeeded',Response());summary=quota.summary()
 assert summary['accounted_tokens']==123 and summary['confirmed_tokens']==123 and summary['reserved_tokens']==0
 assert summary['provider']['headers']=={'x-ratelimit-remaining-tokens':'8000'}

def test_failed_call_keeps_reservation():
 id=quota.reserve('model',200);quota.record(id,'failed')
 assert quota.summary()['reserved_tokens']==200
 with store.connect() as c:assert c.execute('SELECT status FROM ai_usage WHERE id=?',(id,)).fetchone()[0]=='failed'

def test_limit_falls_back_without_network(monkeypatch):
 monkeypatch.setenv('GROQ_API_KEY','test-key');monkeypatch.setattr(settings,'AI_DAILY_REQUEST_LIMIT',1)
 quota.reserve('model',100)
 def fail(*args,**kwargs):raise AssertionError('Network must not be called')
 monkeypatch.setattr('app.services.httpx.post',fail)
 result=narrate({'metrics':{'revenue':'100.00'},'currency':'USD','ai_status':'unavailable'})
 assert result['ai_status']=='quota_limited' and result['metrics']['revenue']=='100.00'

def test_usage_requires_auth():
 with TestClient(app) as c:
  assert c.get('/api/usage').status_code==401
  login(c);assert c.get('/usage').status_code==200 and c.get('/api/usage').status_code==200

def test_new_month_resets_budget_without_deleting_history(monkeypatch):
 quota.reserve('model',200)
 monkeypatch.setattr(quota,'periods',lambda:('2099-02-01','2099-02'))
 assert quota.summary()['monthly_requests']==0
 with store.connect() as c:assert c.execute("SELECT count(*) FROM ai_usage WHERE month='2099-01'").fetchone()[0]==1

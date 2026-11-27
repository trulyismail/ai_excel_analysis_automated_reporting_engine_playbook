import sqlite3,time
import pytest
from app import security,settings,views,store
from fastapi.testclient import TestClient
from app.main import app
from tests.test_web import login

def test_password_hash_and_rotation(monkeypatch):
 encoded=security.hash_password('long-test-password')
 monkeypatch.setenv('APP_PASSWORD_HASH',encoded)
 assert security.verify_password('long-test-password') and not security.verify_password('wrong')
 revision=security.auth_revision();monkeypatch.setenv('APP_PASSWORD_HASH',security.hash_password('different-password'))
 assert security.auth_revision()!=revision

def test_rotation_invalidates_existing_session(monkeypatch):
 with TestClient(app) as c:
  login(c);assert c.get('/api/usage').status_code==200
  monkeypatch.setenv('APP_PASSWORD_HASH',security.hash_password('new-password'))
  assert c.get('/api/usage').status_code==401

def test_recipient_allowlist_blocks_before_network(monkeypatch):
 from app.services import send
 monkeypatch.setenv('EMAIL_RECIPIENT_ALLOWLIST','approved@example.com')
 def fail(*a,**k):raise AssertionError('No network allowed')
 monkeypatch.setattr('smtplib.SMTP_SSL',fail)
 assert send({'to':['other@example.com']},'test')==('recipient_blocked',None)
 assert not security.recipients_allowed(['approved@example.com\r\nBcc:evil@example.com'])
 assert security.recipients_allowed(['APPROVED@example.com'])

def test_persistent_login_throttle(monkeypatch):
 monkeypatch.setenv('SESSION_SECRET','unique-throttle-test-secret-32-characters')
 keys=[security.login_attempt('test-ip') for _ in range(10)]
 assert all(keys) and security.login_attempt('test-ip') is None
 security.clear_attempts(keys[0]);assert security.login_attempt('test-ip') is not None

def test_backup_and_restore(tmp_path,monkeypatch):
 from tools.backup import create_backup
 monkeypatch.setenv('BACKUP_DIR',str(tmp_path/'backups'))
 backup=create_backup()
 assert backup.exists()
 restored=tmp_path/'restored.sqlite3'
 with sqlite3.connect(backup) as source:
  with sqlite3.connect(restored) as destination:source.backup(destination)
 with sqlite3.connect(restored) as c:
  assert c.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
  assert c.execute("SELECT name FROM sqlite_master WHERE name='jobs'").fetchone()

def test_health_without_worker(tmp_path,monkeypatch):
 monkeypatch.setattr(views,'DATA',tmp_path)
 with TestClient(app) as c:
  assert c.get('/health/live').status_code==200
  assert c.get('/health/ready').status_code==503
 (tmp_path/'worker.heartbeat').touch()
 with TestClient(app) as c:assert c.get('/health/ready').status_code==200

def test_production_rejects_insecure_settings(monkeypatch):
 monkeypatch.setenv('APP_ENV','production');monkeypatch.setenv('COOKIE_SECURE','false')
 with pytest.raises(RuntimeError,match='Production requires'):
  with TestClient(app):pass

def test_operations_requires_auth():
 with TestClient(app) as c:
  assert c.get('/operations').status_code==401
  login(c);assert c.get('/operations').status_code==200


def test_unauthorized_upload_rejected_before_body_parsing():
 with TestClient(app) as c:
  r=c.post('/jobs',content=b'not multipart')
  assert r.status_code==401

def test_login_body_is_bounded():
 with TestClient(app) as c:
  assert c.post('/login',content=b'x'*65537).status_code==413

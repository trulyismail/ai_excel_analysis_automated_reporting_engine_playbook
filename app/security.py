import hashlib,hmac,secrets,time
from email.headerregistry import Address
from app.settings import env
from app import store

def hash_password(password):
 salt=secrets.token_bytes(16)
 digest=hashlib.scrypt(password.encode(),salt=salt,n=16384,r=8,p=1)
 return 'scrypt$'+salt.hex()+'$'+digest.hex()

def verify_password(password):
 encoded=env('APP_PASSWORD_HASH')
 if not encoded: return bool(env('APP_PASSWORD')) and hmac.compare_digest(password.encode(),env('APP_PASSWORD').encode())
 try:
  kind,salt,digest=encoded.split('$')
  if kind!='scrypt': return False
  candidate=hashlib.scrypt(password.encode(),salt=bytes.fromhex(salt),n=16384,r=8,p=1)
  return hmac.compare_digest(candidate,bytes.fromhex(digest))
 except (ValueError,TypeError): return False

def auth_revision():
 material='|'.join((env('APP_PASSWORD_HASH') or env('APP_PASSWORD'), env('APP_LOGIN_MODE','both'), env('GOOGLE_LOGIN_ALLOWED_EMAILS'), env('GOOGLE_CLIENT_ID')))
 return hmac.new(env('SESSION_SECRET').encode(),material.encode(),hashlib.sha256).hexdigest()

def password_enabled():
 return env('APP_LOGIN_MODE','both') in ('password','both') and bool(env('APP_PASSWORD_HASH') or env('APP_PASSWORD'))

def google_enabled():
 from app.google_login import ready
 return env('APP_LOGIN_MODE','both') in ('google','both') and ready()

def session_valid(session):
 return (bool(session.get('user')) and session.get('expires',0)>time.time()
         and hmac.compare_digest(session.get('auth_revision',''),auth_revision()))

def establish_session(session,user,remember=False,subject=None):
 session.clear()
 session.update(user=user,csrf=secrets.token_urlsafe(32),auth_revision=auth_revision(),
                expires=time.time()+(604800 if remember else 3600))
 if subject: session['google_subject']=subject

def login_attempt(ip):
 key=hmac.new(env('SESSION_SECRET').encode(),ip.encode(),hashlib.sha256).hexdigest();now=time.time()
 with store.global_connect() as c:
  c.execute('BEGIN IMMEDIATE');c.execute('DELETE FROM login_attempts WHERE started<?',(now-600,))
  row=c.execute('SELECT attempts FROM login_attempts WHERE key=?',(key,)).fetchone()
  if row and row['attempts']>=10: return None
  c.execute('INSERT INTO login_attempts VALUES(?,?,1) ON CONFLICT(key) DO UPDATE SET attempts=attempts+1',(key,now))
 return key

def clear_attempts(key):
 with store.global_connect() as c: c.execute('DELETE FROM login_attempts WHERE key=?',(key,))

def normalized_address(value):
 if not value or any(ch in value for ch in '\r\n,;<>'): return None
 try:
  address=Address(addr_spec=value.strip())
  if not address.username or not address.domain or '.' not in address.domain: return None
  return address.addr_spec.lower()
 except (ValueError,TypeError): return None

def allowed_recipients():
 return {address for raw in env('EMAIL_RECIPIENT_ALLOWLIST').split(',') if (address:=normalized_address(raw))}

def recipients_allowed(recipients):
 allowed=allowed_recipients()
 return bool(recipients) and all(normalized_address(r) in allowed for r in recipients)

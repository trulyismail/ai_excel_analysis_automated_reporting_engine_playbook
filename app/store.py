import json, sqlite3, time
from app.settings import DATA
DB = DATA / 'reports.sqlite3'
class ClosingConnection(sqlite3.Connection):
 def __exit__(self, *args):
  try: return super().__exit__(*args)
  finally: self.close()

def connect():
 from app.tenancy import current,directory
 return _connect(directory()/'reports.sqlite3' if current.get() else DB)

def global_connect(): return _connect(DB)

def _connect(path):
 c=sqlite3.connect(path, timeout=30, factory=ClosingConnection); c.row_factory=sqlite3.Row
 c.execute('PRAGMA journal_mode=WAL'); return c
def init():
 with connect() as c:
  c.execute("CREATE TABLE IF NOT EXISTS jobs (id TEXT PRIMARY KEY, submission TEXT UNIQUE, filename TEXT, status TEXT, created REAL, updated REAL, error TEXT DEFAULT '', result TEXT, email_status TEXT DEFAULT 'not_sent', email_id TEXT, email_attempt REAL, email_payload TEXT)")
  for name,kind in [('profile','TEXT'),('currency','TEXT'),('source_hash','TEXT')]:
   if name not in {row[1] for row in c.execute('PRAGMA table_info(jobs)')}: c.execute(f'ALTER TABLE jobs ADD COLUMN {name} {kind}')
  c.execute('CREATE TABLE IF NOT EXISTS oauth_states (state TEXT PRIMARY KEY, binding TEXT, verifier TEXT, created REAL)')
  c.execute('CREATE TABLE IF NOT EXISTS google_login_states (state TEXT PRIMARY KEY, binding TEXT, verifier TEXT, nonce TEXT, created REAL, remember INTEGER)')
  c.execute('CREATE TABLE IF NOT EXISTS google_login_identities (email TEXT PRIMARY KEY, subject TEXT NOT NULL UNIQUE)')
  c.execute('CREATE TABLE IF NOT EXISTS workspace_accounts (key TEXT PRIMARY KEY, subject TEXT NOT NULL UNIQUE, email TEXT NOT NULL)')
  c.execute('CREATE TABLE IF NOT EXISTS ai_usage (id TEXT PRIMARY KEY, created REAL, day TEXT, month TEXT, model TEXT, reserved_tokens INTEGER, total_tokens INTEGER, status TEXT, headers TEXT)')
  c.execute('CREATE INDEX IF NOT EXISTS ai_usage_month ON ai_usage(month)')
  c.execute('CREATE TABLE IF NOT EXISTS login_attempts (key TEXT PRIMARY KEY, started REAL, attempts INTEGER)')
  c.execute('CREATE TABLE IF NOT EXISTS events (id TEXT PRIMARY KEY, created REAL)')
def get(id):
 with connect() as c: row=c.execute('SELECT * FROM jobs WHERE id=?',(id,)).fetchone()
 return dict(row) if row else None
def update(id, **values):
 values['updated']=time.time()
 with connect() as c: c.execute('UPDATE jobs SET '+','.join(k+'=?' for k in values)+' WHERE id=?',[*values.values(),id])
def recent():
 with connect() as c: return [dict(r) for r in c.execute('SELECT id,filename,status,created,email_status FROM jobs ORDER BY created DESC LIMIT 100')]
init()

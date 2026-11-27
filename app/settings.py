import os
from contextvars import ContextVar
from pathlib import Path
from dotenv import load_dotenv
ROOT = Path(__file__).resolve().parents[1]
ENV_FILE=Path(os.getenv('LEDGER_ENV_FILE',str(ROOT/'.env'))).resolve()
load_dotenv(ENV_FILE)
DATA = Path(os.getenv('DATA_DIR', str(ROOT / 'data'))).resolve()
UPLOADS = Path(os.getenv('UPLOAD_DIR', str(ROOT / '.tmp' / 'uploads'))).resolve()
for path in (DATA, UPLOADS): path.mkdir(parents=True, exist_ok=True)
WORKSPACE_CONTEXT=ContextVar('workspace',default=None)
def env(name, default=''):
 account=WORKSPACE_CONTEXT.get()
 if account:
  scoped={'GMAIL_ADDRESS':account['email'],'REPORT_RECIPIENT_EMAIL':account['email'],
          'EMAIL_RECIPIENT_ALLOWLIST':account['email'],'GMAIL_AUTH_MODE':'oauth',
          'EMAIL_PROVIDER':'gmail','GMAIL_APP_PASSWORD':'','GOOGLE_REFRESH_TOKEN':''}
  if name in scoped: return scoped[name]
 return os.getenv(name,default)


def positive_setting(name, default):
 try: value=int(env(name,str(default)))
 except ValueError: raise RuntimeError(f'{name} must be a positive integer.')
 if value < 1: raise RuntimeError(f'{name} must be a positive integer.')
 return value

MAX_UPLOAD_MB=positive_setting('MAX_UPLOAD_MB',50)
MAX_DATA_ROWS=positive_setting('MAX_DATA_ROWS',500000)
MAX_EXPANDED_MB=positive_setting('MAX_EXPANDED_MB',500)
JOB_TIMEOUT_SECONDS=positive_setting('JOB_TIMEOUT_SECONDS',600)

APP_TIMEZONE=env('APP_TIMEZONE','Africa/Lagos')
AI_DAILY_REQUEST_LIMIT=positive_setting('AI_DAILY_REQUEST_LIMIT',1000)
AI_MONTHLY_REQUEST_LIMIT=positive_setting('AI_MONTHLY_REQUEST_LIMIT',10000)
AI_MONTHLY_TOKEN_LIMIT=positive_setting('AI_MONTHLY_TOKEN_LIMIT',20000000)
AI_MAX_OUTPUT_TOKENS=positive_setting('AI_MAX_OUTPUT_TOKENS',1200)
MAX_PENDING_JOBS=positive_setting('MAX_PENDING_JOBS',30)

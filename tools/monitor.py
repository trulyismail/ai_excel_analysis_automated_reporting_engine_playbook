"""Health probe for a systemd timer; sends no email or external messages."""
import sys
import httpx
from app.settings import DATA,env

def probe():
 try:
  response=httpx.get(env('HEALTH_URL','http://127.0.0.1:8000/health/ready'),timeout=10)
  if response.status_code!=200: raise RuntimeError('App or worker is unavailable.')
  return True
 except Exception: return False
if __name__=='__main__':
 healthy=probe();print('Ledger readiness: '+('healthy' if healthy else 'UNHEALTHY - inspect web and worker services'))
 sys.exit(0 if healthy else 1)

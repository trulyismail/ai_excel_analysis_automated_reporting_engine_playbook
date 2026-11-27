"""Read-only configuration check. Does not contact external APIs or expose secrets."""
import json
from app.services import email_configured, configured
from app.settings import ROOT, env
from app.google_oauth import redirect_uri
from app import security
checks={
 'password_signin_available':security.password_enabled(),
 'google_signin_available':security.google_enabled(),
 'private_token_key_present':len(env('WORKSPACE_TOKEN_KEY'))>=32,
 'session_secret_length_ok':len(env('SESSION_SECRET'))>=32,
 'groq_key_present':configured('GROQ_API_KEY'),
 'gmail_configuration_present':email_configured(),
 'recipient_present':configured('REPORT_RECIPIENT_EMAIL'),
 'oauth_mode':env('GMAIL_AUTH_MODE','oauth')=='oauth',
}
try:
 redirect_uri(); checks['callback_url_valid']=True
except ValueError: checks['callback_url_valid']=False
try:
 profile=json.loads((ROOT/'config/sales.json').read_text()); checks['profile_fields_present']=all(k in profile['columns'] for k in ('date','product','revenue','cost'))
except Exception: checks['profile_fields_present']=False
print(json.dumps(checks,indent=2))
print('Presence checks only. Live services, client data semantics and deployment still require acceptance tests.')

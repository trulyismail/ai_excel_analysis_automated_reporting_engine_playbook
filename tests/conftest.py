import os, tempfile
os.environ['DATA_DIR']=tempfile.mkdtemp(prefix='ledger-tests-')
os.environ['APP_PASSWORD']='test-password'
os.environ['SESSION_SECRET']='test-session-secret-with-more-than-32-characters'
os.environ['GROQ_API_KEY']=''
os.environ['RESEND_API_KEY']=''
os.environ['REPORT_CURRENCY']='USD'

os.environ['UPLOAD_DIR']=tempfile.mkdtemp(prefix='ledger-uploads-tests-')

os.environ['EMAIL_PROVIDER']='gmail'
os.environ['GMAIL_ADDRESS']=''
os.environ['GMAIL_APP_PASSWORD']=''

os.environ['GMAIL_AUTH_MODE']='app_password'
os.environ['GOOGLE_CLIENT_ID']=''
os.environ['GOOGLE_CLIENT_SECRET']=''
os.environ['GOOGLE_REFRESH_TOKEN']=''

os.environ['APP_PASSWORD_HASH']=''
os.environ['APP_ENV']='development'
os.environ['EMAIL_RECIPIENT_ALLOWLIST']='recipient@example.com,sender@gmail.com,test@example.com'

os.environ['APP_LOGIN_MODE']='both'
os.environ['GOOGLE_LOGIN_REDIRECT_URI']=''
os.environ['GOOGLE_LOGIN_ALLOWED_EMAILS']=''
os.environ['APP_PUBLIC_URL']=''
os.environ['EMAIL_FROM_NAME']='Ledger Reports'

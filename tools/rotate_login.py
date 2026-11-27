"""Run locally: prompts without echo and replaces the application password hash."""
from getpass import getpass
from dotenv import set_key,unset_key
from app.settings import ENV_FILE
from app.security import hash_password

def main():
 password=getpass('New application password (at least 14 characters): ')
 if len(password)<14: raise SystemExit('Use at least 14 characters.')
 if password!=getpass('Confirm password: '): raise SystemExit('Passwords did not match.')
 set_key(str(ENV_FILE),'APP_PASSWORD_HASH',hash_password(password));unset_key(str(ENV_FILE),'APP_PASSWORD')
 print('Application password rotated. Restart web and worker services; previous sessions will be rejected. No password printed.')
if __name__=='__main__': main()

"""Dashboard identity only. This flow never requests or stores Gmail tokens."""
import base64
import hashlib
import hmac
import secrets
import time
from urllib.parse import urlencode, urlparse

import httpx
from google.auth.transport.requests import Request
from google.oauth2 import id_token

from app import store
from app.settings import env


class LoginError(ValueError):
    pass


def allowed_emails():
    return {email.strip().lower() for email in env('GOOGLE_LOGIN_ALLOWED_EMAILS').split(',') if email.strip()}


def ready():
    return all(env(key) for key in ('GOOGLE_CLIENT_ID', 'GOOGLE_CLIENT_SECRET', 'GOOGLE_LOGIN_REDIRECT_URI'))


def redirect_uri():
    uri = env('GOOGLE_LOGIN_REDIRECT_URI')
    parsed = urlparse(uri)
    if parsed.username or parsed.password or parsed.query or parsed.fragment or not parsed.hostname:
        raise LoginError('Invalid Google sign-in callback configuration.')
    if parsed.scheme != 'https' and not (env('APP_ENV') != 'production' and parsed.scheme == 'http' and parsed.hostname in ('localhost', '127.0.0.1')):
        raise LoginError('Google sign-in requires HTTPS outside local development.')
    return uri


def begin(binding, remember=False):
    if not ready():
        raise LoginError('Google sign-in is not configured. Contact your workspace administrator.')
    state, verifier, nonce = (secrets.token_urlsafe(32) for _ in range(3))
    callback = redirect_uri()
    with store.global_connect() as connection:
        connection.execute('DELETE FROM google_login_states WHERE created < ?', (time.time() - 600,))
        connection.execute('INSERT INTO google_login_states VALUES (?, ?, ?, ?, ?, ?)',
                           (state, binding, verifier, nonce, time.time(), int(remember)))
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b'=').decode()
    return 'https://accounts.google.com/o/oauth2/v2/auth?' + urlencode({
        'client_id': env('GOOGLE_CLIENT_ID'), 'redirect_uri': callback,
        'response_type': 'code', 'scope': 'openid email', 'state': state,
        'nonce': nonce, 'code_challenge': challenge, 'code_challenge_method': 'S256',
        'prompt': 'select_account',
    })


class TimedRequest(Request):
    def __call__(self, *args, **kwargs):
        kwargs['timeout'] = 10
        return super().__call__(*args, **kwargs)


def finish(state, binding, code):
    with store.global_connect() as connection:
        connection.execute('BEGIN IMMEDIATE')
        row = connection.execute('SELECT * FROM google_login_states WHERE state=?', (state,)).fetchone()
        if not row or time.time() - row['created'] > 600 or not binding or not hmac.compare_digest(row['binding'], binding):
            raise LoginError('This sign-in attempt expired. Please try again.')
        connection.execute('DELETE FROM google_login_states WHERE state=?', (state,))
    try:
        response = httpx.post('https://oauth2.googleapis.com/token', data={
            'client_id': env('GOOGLE_CLIENT_ID'), 'client_secret': env('GOOGLE_CLIENT_SECRET'),
            'code': code, 'code_verifier': row['verifier'], 'redirect_uri': redirect_uri(),
            'grant_type': 'authorization_code',
        }, timeout=15)
        response.raise_for_status()
        claims = id_token.verify_oauth2_token(response.json()['id_token'], TimedRequest(), env('GOOGLE_CLIENT_ID'))
        if not hmac.compare_digest(str(claims.get('nonce', '')), row['nonce']):
            raise LoginError('Google sign-in could not be verified. Please try again.')
        email = str(claims.get('email', '')).lower()
        subject = claims.get('sub')
        allowed = allowed_emails()
        if (claims.get('email_verified') is not True or (allowed and email not in allowed)
                or not isinstance(subject, str) or not subject or not email):
            raise LoginError('This Google account does not have access. Choose the approved workspace account.')
        from app.tenancy import register
        register(subject, email)
        return email, subject, bool(row['remember'])
    except LoginError:
        raise
    except Exception as error:
        raise LoginError('Google sign-in could not be completed. Please try again.') from error

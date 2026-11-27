"""Request/worker workspace context. Never select a workspace from a URL or form."""
import base64
import hashlib
import os
import re
from contextlib import contextmanager

from cryptography.fernet import Fernet
from dotenv import dotenv_values, set_key

from app.settings import DATA, UPLOADS, WORKSPACE_CONTEXT

current = WORKSPACE_CONTEXT


def key_for(subject):
    return hashlib.sha256(('google:' + subject).encode()).hexdigest()


def directory(key=None):
    key = key or current.get()['key']
    if not re.fullmatch(r'[a-f0-9]{64}', key):
        raise ValueError('Invalid workspace key.')
    return DATA / 'workspaces' / key


def uploads():
    return directory() / 'uploads' if current.get() else UPLOADS


@contextmanager
def use(account):
    token = current.set(account)
    try:
        yield
    finally:
        current.reset(token)


def cipher():
    material = os.environ.get('WORKSPACE_TOKEN_KEY') or os.environ['SESSION_SECRET']
    return Fernet(base64.urlsafe_b64encode(hashlib.sha256(material.encode()).digest()))


def save_refresh_token(value):
    path = directory() / '.env'
    set_key(str(path), 'GOOGLE_REFRESH_TOKEN_ENCRYPTED', cipher().encrypt(value.encode()).decode())
    if os.name != 'nt':
        path.chmod(0o600)


def refresh_token():
    path = directory() / '.env'
    value = dotenv_values(path).get('GOOGLE_REFRESH_TOKEN_ENCRYPTED') if path.exists() else None
    if not value:
        return ''
    try:
        return cipher().decrypt(value.encode()).decode()
    except Exception:
        return ''  # Key changes require Gmail reconnection; never fall back to another account.


def register(subject, email):
    from app import store
    account = {'key': key_for(subject), 'subject': subject, 'email': email}
    path = directory(account['key'])
    path.mkdir(parents=True, exist_ok=True, mode=0o700)
    (path / 'uploads').mkdir(exist_ok=True, mode=0o700)
    with use(account):
        store.init()
    with store.global_connect() as connection:
        connection.execute('INSERT INTO workspace_accounts VALUES (?, ?, ?) ON CONFLICT(key) DO UPDATE SET email=excluded.email',
                           (account['key'], subject, email))
    return account


def accounts():
    from app import store
    with store.global_connect() as connection:
        return [dict(row) for row in connection.execute('SELECT * FROM workspace_accounts ORDER BY key')]


def account_for(subject):
    from app import store
    with store.global_connect() as connection:
        row = connection.execute('SELECT * FROM workspace_accounts WHERE key=? AND subject=?', (key_for(subject), subject)).fetchone()
    return dict(row) if row else None


class WorkspaceMiddleware:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        from app.security import session_valid
        from starlette.responses import Response
        session = scope.get('session', {})
        account = None
        if scope['type'] == 'http' and session_valid(session) and session.get('google_subject'):
            account = account_for(session['google_subject'])
            if not account:
                return await Response('Workspace unavailable. Sign in again.', status_code=401)(scope, receive, send)
        with use(account):
            await self.app(scope, receive, send)

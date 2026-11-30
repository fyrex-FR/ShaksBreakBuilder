"""Mot de passe partagé (une seule utilisatrice). Sans BUILDER_PASSWORD (dev local), pas d'authentification."""
import hashlib
import hmac
import os
import time

COOKIE = 'sbb_session'
MAX_AGE = 60 * 60 * 24 * 30


def enabled() -> bool:
    return bool(os.environ.get('BUILDER_PASSWORD'))


def _secret() -> bytes:
    return (os.environ.get('BUILDER_SECRET') or os.environ.get('BUILDER_PASSWORD') or '').encode()


def check_password(given: str) -> bool:
    return hmac.compare_digest((given or '').encode(), os.environ.get('BUILDER_PASSWORD', '').encode())


def make_token() -> str:
    ts = str(int(time.time()))
    sig = hmac.new(_secret(), ts.encode(), hashlib.sha256).hexdigest()
    return f'{ts}.{sig}'


def valid_token(token: str | None) -> bool:
    if not token or '.' not in token:
        return False
    ts, sig = token.split('.', 1)
    if not ts.isdigit() or time.time() - int(ts) > MAX_AGE:
        return False
    return hmac.compare_digest(sig, hmac.new(_secret(), ts.encode(), hashlib.sha256).hexdigest())

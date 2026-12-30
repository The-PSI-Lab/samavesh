"""Server-side sessions shared by all hosted application workers."""

from base64 import urlsafe_b64encode
import hashlib
from secrets import token_urlsafe
import time

from cryptography.fernet import Fernet, InvalidToken
from flask import current_app

from tea_engine.projects import database


def token_cipher():
    secret = current_app.secret_key
    if isinstance(secret, str):
        secret = secret.encode()
    key = hashlib.sha256(b"SAMAVESH auth session token\0" + secret).digest()
    return Fernet(urlsafe_b64encode(key))


def digest(session_id):
    return hashlib.sha256(session_id.encode()).hexdigest()


def storage(*, write=False):
    return database(None, dsn=current_app.config["SAMAVESH_POSTGRES_DSN"], write=write)


def start(account_id, access_token, expires_at):
    session_id = token_urlsafe(32)
    encrypted = token_cipher().encrypt(access_token.encode()).decode()
    with storage(write=True) as connection:
        connection.execute("DELETE FROM auth_sessions WHERE expires_at <= ?", (int(time.time()),))
        connection.execute(
            "INSERT INTO auth_sessions(session_digest, account_id, encrypted_access_token, expires_at) "
            "VALUES (?, ?, ?, ?)",
            (digest(session_id), account_id, encrypted, expires_at),
        )
    return session_id


def account(session_id):
    with storage() as connection:
        row = connection.execute(
            "SELECT account_id FROM auth_sessions WHERE session_digest = ? AND expires_at > ?",
            (digest(session_id), int(time.time())),
        ).fetchone()
    return row["account_id"] if row else None


def end(session_id):
    with storage(write=True) as connection:
        row = connection.execute(
            "DELETE FROM auth_sessions WHERE session_digest = ? RETURNING encrypted_access_token",
            (digest(session_id),),
        ).fetchone()
    if not row:
        return None
    try:
        return token_cipher().decrypt(row["encrypted_access_token"].encode()).decode()
    except InvalidToken:
        current_app.logger.warning("Could not decrypt a discarded SAMAVESH session.")
        return None

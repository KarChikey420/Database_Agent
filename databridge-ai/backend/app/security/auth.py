from datetime import datetime, timedelta, timezone
from hashlib import scrypt
from hmac import compare_digest
import secrets
import sqlite3
from uuid import uuid4

import jwt

from app.database.metadata import Metadata
from app.utils.errors import AppError


class Auth:
    def __init__(self, metadata: Metadata, signing_key: str):
        self.metadata = metadata
        self.key = signing_key
        self.dummy = self._hash("unused lookup sentinel")

    @staticmethod
    def _derive(password: str, salt: bytes) -> bytes:
        return scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1)

    @classmethod
    def _hash(cls, password: str) -> str:
        salt = secrets.token_bytes(16)
        return f"{salt.hex()}:{cls._derive(password, salt).hex()}"

    def create_user(self, username: str, password: str) -> str:
        username = username.strip().casefold()
        if not 1 <= len(username) <= 128 or not 12 <= len(password) <= 256:
            raise AppError(400, "account_invalid", "Provide a username and a password of 12 to 256 characters.")
        user_id = str(uuid4())
        try:
            with self.metadata.transaction() as db:
                db.execute("INSERT INTO users VALUES (?, ?, ?)", (user_id, username, self._hash(password)))
        except sqlite3.IntegrityError:
            raise AppError(409, "account_exists", "That username already exists.") from None
        return user_id

    def login(self, username: str, password: str) -> str:
        with self.metadata.transaction() as db:
            user = db.execute("SELECT * FROM users WHERE username = ?", (username.strip().casefold(),)).fetchone()
        salt, expected = (user["password_hash"] if user else self.dummy).split(":")
        matches = compare_digest(self._derive(password, bytes.fromhex(salt)), bytes.fromhex(expected))
        if not user or not matches:
            raise AppError(401, "invalid_credentials", "Incorrect username or password.")
        now = datetime.now(timezone.utc)
        return jwt.encode(
            {"sub": user["id"], "iss": "databridge", "iat": now, "exp": now + timedelta(hours=8)},
            self.key, algorithm="HS256",
        )

    def identify(self, token: str) -> str:
        try:
            payload = jwt.decode(
                token, self.key, algorithms=["HS256"], issuer="databridge",
                options={"require": ["sub", "iss", "iat", "exp"]},
            )
        except jwt.InvalidTokenError:
            raise AppError(401, "invalid_session", "Sign in to continue.") from None
        with self.metadata.transaction() as db:
            exists = db.execute("SELECT id FROM users WHERE id = ?", (payload["sub"],)).fetchone()
        if not exists:
            raise AppError(401, "invalid_session", "Sign in to continue.")
        return payload["sub"]

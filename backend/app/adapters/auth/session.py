from __future__ import annotations

import hashlib
import hmac
import json
import logging
import secrets
import time
from typing import Optional

log = logging.getLogger(__name__)


class SessionManager:
    def __init__(self, secret_key: str, cookie_name: str = "snoopy_session",
                 max_age: int = 30 * 24 * 60 * 60):
        self._secret = secret_key.encode()
        self.cookie_name = cookie_name
        self.max_age = max_age

    def create_token(self, user_id: str, role: str) -> str:
        payload = {
            "uid": user_id,
            "role": role,
            "iat": int(time.time()),
            "exp": int(time.time()) + self.max_age,
            "jti": secrets.token_hex(8),
        }
        data = json.dumps(payload, separators=(",", ":"))
        sig = hmac.new(self._secret, data.encode(), hashlib.sha256).hexdigest()
        return f"{data}.{sig}"

    def verify_token(self, token: str) -> Optional[dict]:
        try:
            parts = token.rsplit(".", 1)
            if len(parts) != 2:
                return None
            data_str, sig = parts
            expected = hmac.new(self._secret, data_str.encode(), hashlib.sha256).hexdigest()
            if not hmac.compare_digest(sig, expected):
                return None
            payload = json.loads(data_str)
            if payload.get("exp", 0) < time.time():
                return None
            return payload
        except Exception:
            return None

    def create_csrf_token(self, session_token: str) -> str:
        return hmac.new(
            self._secret,
            f"csrf:{session_token}".encode(),
            hashlib.sha256,
        ).hexdigest()[:32]

    def verify_csrf(self, session_token: str, csrf_token: str) -> bool:
        expected = self.create_csrf_token(session_token)
        return hmac.compare_digest(expected, csrf_token)

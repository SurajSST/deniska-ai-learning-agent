import hashlib, hmac, secrets, threading, time
from collections import deque
from functools import lru_cache
from urllib.parse import urlsplit
from fastapi import Depends, HTTPException, Request
from backend.app.core.admin_store import AdminSession, AdminStore, get_admin_store
from backend.app.core.config import settings
SESSION_COOKIE = "deniska_admin_session"
LOGIN_WINDOW_SECONDS, LOGIN_MAX_ATTEMPTS, PASSWORD_HASH_ITERATIONS = 300, 5, 310_000
_PASSWORD_HASH_SALT = secrets.token_bytes(16)
class LoginRateLimiter:
    def __init__(self):
        self._attempts: dict[str, deque[float]] = {}
        self._lock = threading.Lock()
    def reset(self, key: str) -> None:
        with self._lock: self._attempts.pop(key, None)
    def clear(self) -> None:
        with self._lock: self._attempts.clear()
    def check(self, key: str) -> int:
        now = time.monotonic()
        with self._lock:
            if len(self._attempts) >= 1024 and key not in self._attempts:
                self._attempts.pop(min(self._attempts, key=lambda x: self._attempts[x][-1]), None)
            attempts = self._attempts.setdefault(key, deque())
            while attempts and now - attempts[0] >= LOGIN_WINDOW_SECONDS: attempts.popleft()
            if len(attempts) >= LOGIN_MAX_ATTEMPTS: return max(1, int(LOGIN_WINDOW_SECONDS - now + attempts[0]))
            attempts.append(now)
            return 0
login_rate_limiter = LoginRateLimiter()
@lru_cache(maxsize=4)
def _password_hash(username: str, password: str) -> bytes:
    return hashlib.pbkdf2_hmac("sha256", password.encode(), _PASSWORD_HASH_SALT + username.encode(), PASSWORD_HASH_ITERATIONS)
def credentials_match(username: str, password: str) -> bool:
    owner = settings.admin_username or ""
    secret = settings.admin_password.get_secret_value() if settings.admin_password else ""
    if not owner or len(secret) < 14:
        raise HTTPException(503, "Admin login is not configured. Set ADMIN_USERNAME and a 14-character ADMIN_PASSWORD.")
    matches = hmac.compare_digest(username.encode(), owner.encode())
    candidate = hashlib.pbkdf2_hmac("sha256", password.encode(), _PASSWORD_HASH_SALT + owner.encode(), PASSWORD_HASH_ITERATIONS)
    return matches and hmac.compare_digest(candidate, _password_hash(owner, secret))
def validate_same_origin(request: Request) -> None:
    if request.headers.get("sec-fetch-site", "").lower() == "cross-site":
        raise HTTPException(403, "Cross-site request rejected.")
    origin = request.headers.get("origin")
    if origin:
        parsed = urlsplit(origin)
        if parsed.scheme != request.url.scheme or parsed.netloc.lower() != request.headers.get("host", "").lower():
            raise HTTPException(403, "Cross-origin request rejected.")
def validate_csrf(request: Request, session: AdminSession) -> None:
    validate_same_origin(request)
    token = request.headers.get("x-csrf-token", "")
    if not token or not hmac.compare_digest(token.encode(), session.csrf_token.encode()):
        raise HTTPException(403, "A valid CSRF token is required.")
def require_admin_session(request: Request, store: AdminStore = Depends(get_admin_store)) -> AdminSession:
    session = store.get_session(request.cookies.get(SESSION_COOKIE))
    if session is None: raise HTTPException(401, "Admin authentication required.")
    return session

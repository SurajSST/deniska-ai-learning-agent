import hashlib, json, secrets, sqlite3, time
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Iterator
from backend.app.core.config import settings
SESSION_TTL_SECONDS = 12 * 60 * 60
PROJECT_ROOT = Path(__file__).resolve().parents[3]
@dataclass(frozen=True)
class AdminSession:
    csrf_token: str
    expires_at: int
class AdminStore:
    """SQLite persistence for private admin settings and sessions."""
    def __init__(self, path: Path | None = None):
        directory = settings.data_dir
        if not directory.is_absolute():
            directory = PROJECT_ROOT / directory
        self.path = path or directory / "admin.sqlite3"
    @contextmanager
    def _connection(self) -> Iterator[sqlite3.Connection]:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        db = sqlite3.connect(self.path, timeout=5)
        db.row_factory = sqlite3.Row
        try:
            db.execute("CREATE TABLE IF NOT EXISTS admin_settings (key TEXT PRIMARY KEY, value TEXT NOT NULL, updated_at INTEGER NOT NULL)")
            db.execute("CREATE TABLE IF NOT EXISTS admin_sessions (token_hash TEXT PRIMARY KEY, csrf_token TEXT NOT NULL, expires_at INTEGER NOT NULL)")
            db.execute("CREATE TABLE IF NOT EXISTS admin_audit (id INTEGER PRIMARY KEY AUTOINCREMENT, action TEXT NOT NULL, created_at INTEGER NOT NULL)")
            yield db
            db.commit()
        except Exception:
            db.rollback()
            raise
        finally:
            db.close()
    @staticmethod
    def _token_hash(token: str) -> str:
        return hashlib.sha256(token.encode()).hexdigest()
    def create_session(self) -> tuple[str, AdminSession]:
        token, now = secrets.token_urlsafe(32), int(time.time())
        session = AdminSession(secrets.token_urlsafe(32), now + SESSION_TTL_SECONDS)
        with self._connection() as db:
            db.execute("DELETE FROM admin_sessions WHERE expires_at <= ?", (now,))
            db.execute("INSERT INTO admin_sessions VALUES (?, ?, ?)", (self._token_hash(token), session.csrf_token, session.expires_at))
        return token, session
    def get_session(self, token: str | None) -> AdminSession | None:
        if not token:
            return None
        hashed = self._token_hash(token)
        with self._connection() as db:
            row = db.execute("SELECT csrf_token, expires_at FROM admin_sessions WHERE token_hash = ?", (hashed,)).fetchone()
            if row is None:
                return None
            if row["expires_at"] <= int(time.time()):
                db.execute("DELETE FROM admin_sessions WHERE token_hash = ?", (hashed,))
                return None
            return AdminSession(row["csrf_token"], row["expires_at"])
    def delete_session(self, token: str | None) -> None:
        if token:
            with self._connection() as db:
                db.execute("DELETE FROM admin_sessions WHERE token_hash = ?", (self._token_hash(token),))
    def read_settings(self, defaults: dict) -> dict:
        with self._connection() as db:
            row = db.execute("SELECT value FROM admin_settings WHERE key='main'").fetchone()
            if row is None:
                db.execute("INSERT INTO admin_settings VALUES ('main', ?, ?)", (json.dumps(defaults, ensure_ascii=False), int(time.time())))
                return defaults
            return json.loads(row["value"])
    def write_settings(self, value: dict) -> None:
        with self._connection() as db:
            db.execute("INSERT INTO admin_settings VALUES ('main', ?, ?) ON CONFLICT(key) DO UPDATE SET value=excluded.value, updated_at=excluded.updated_at", (json.dumps(value, ensure_ascii=False), int(time.time())))
    def log_action(self, action: str) -> None:
        with self._connection() as db:
            db.execute("INSERT INTO admin_audit(action, created_at) VALUES (?, ?)", (action, int(time.time())))

    def list_audit(self, limit: int = 50) -> list[dict]:
        with self._connection() as db:
            rows = db.execute("SELECT action, created_at FROM admin_audit ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
            return [dict(row) for row in rows]

def get_admin_store() -> AdminStore:
    return AdminStore()

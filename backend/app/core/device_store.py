import sqlite3
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from backend.app.core.admin_store import PROJECT_ROOT
from backend.app.core.config import settings


class DeviceStore:
    """Persist the latest authenticated heartbeat for each provisioned device."""

    def __init__(self, path: Path | None = None) -> None:
        directory = settings.data_dir
        if not directory.is_absolute():
            directory = PROJECT_ROOT / directory
        self.path = path or directory / "devices.sqlite3"

    @contextmanager
    def _connection(self) -> Iterator[sqlite3.Connection]:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        db = sqlite3.connect(self.path, timeout=5)
        db.row_factory = sqlite3.Row
        try:
            db.execute(
                """
                CREATE TABLE IF NOT EXISTS device_status (
                    device_id TEXT PRIMARY KEY,
                    firmware_version TEXT NOT NULL,
                    wifi_rssi INTEGER NOT NULL,
                    last_request_id TEXT NOT NULL,
                    last_seen_at INTEGER NOT NULL
                )
                """
            )
            columns = {row["name"] for row in db.execute("PRAGMA table_info(device_status)")}
            for name, declaration in {
                "platform": "TEXT NOT NULL DEFAULT 'legacy_device'",
                "software_version": "TEXT NOT NULL DEFAULT ''",
                "hostname": "TEXT NOT NULL DEFAULT ''",
                "uptime_seconds": "INTEGER NOT NULL DEFAULT 0",
            }.items():
                if name not in columns:
                    db.execute(f"ALTER TABLE device_status ADD COLUMN {name} {declaration}")
            yield db
            db.commit()
        except Exception:
            db.rollback()
            raise
        finally:
            db.close()

    def record_heartbeat(
        self,
        *,
        device_id: str,
        firmware_version: str,
        wifi_rssi: int,
        request_id: str,
    ) -> None:
        now = int(time.time())
        with self._connection() as db:
            db.execute(
                """
                INSERT INTO device_status
                    (device_id, firmware_version, wifi_rssi, last_request_id, last_seen_at)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(device_id) DO UPDATE SET
                    firmware_version=excluded.firmware_version,
                    wifi_rssi=excluded.wifi_rssi,
                    last_request_id=excluded.last_request_id,
                    last_seen_at=excluded.last_seen_at
                """,
                (device_id, firmware_version, wifi_rssi, request_id, now),
            )

    def list_devices(self) -> list[dict]:
        with self._connection() as db:
            rows = db.execute(
                """
                SELECT device_id, firmware_version, wifi_rssi,
                       last_request_id, last_seen_at, platform,
                       software_version, hostname, uptime_seconds
                FROM device_status
                ORDER BY last_seen_at DESC
                """
            ).fetchall()
        return [dict(row) for row in rows]

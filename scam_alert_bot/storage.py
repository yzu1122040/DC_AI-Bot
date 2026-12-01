import os
from contextlib import closing
from datetime import datetime, timezone

import mysql.connector


class AlertStore:
    def __init__(self, password: str) -> None:
        self.options = {
            "host": os.getenv("MYSQL_HOST", "127.0.0.1"),
            "port": int(os.getenv("MYSQL_PORT", "3306")),
            "database": os.getenv("MYSQL_DATABASE", "scam_alert"),
            "user": os.getenv("MYSQL_USER", "scam_alert"),
            "password": password,
            "connection_timeout": 5,
            "read_timeout": 5,
            "write_timeout": 5,
        }

    @classmethod
    def from_env(cls):
        password = os.getenv("MYSQL_PASSWORD")
        return cls(password) if password else None

    def initialize(self) -> None:
        with closing(mysql.connector.connect(**self.options)) as conn, closing(conn.cursor()) as cursor:
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS alerts (
                    warning_id BIGINT UNSIGNED PRIMARY KEY,
                    guild_id BIGINT UNSIGNED NOT NULL,
                    channel_id BIGINT UNSIGNED NOT NULL,
                    message_id BIGINT UNSIGNED NOT NULL,
                    category VARCHAR(32) NOT NULL,
                    warned_at DATETIME(6) NOT NULL,
                    INDEX recent_alerts (warned_at, warning_id),
                    INDEX category_alerts (category, warned_at, warning_id)
                )
            """)
            conn.commit()

    def record(self, warning_id: int, guild_id: int, channel_id: int,
               message_id: int, category: str, warned_at: datetime) -> None:
        with closing(mysql.connector.connect(**self.options)) as conn, closing(conn.cursor()) as cursor:
            cursor.execute("""
                INSERT INTO alerts (warning_id, guild_id, channel_id, message_id, category, warned_at)
                VALUES (%s, %s, %s, %s, %s, %s)
                ON DUPLICATE KEY UPDATE warning_id = alerts.warning_id
            """, (warning_id, guild_id, channel_id, message_id, category,
                  warned_at.astimezone(timezone.utc).replace(tzinfo=None)))
            conn.commit()

    def list_alerts(self, category: str | None, limit: int, offset: int, *,
                    start: datetime | None = None, before: datetime | None = None) -> list[dict]:
        query = """
            SELECT warning_id, guild_id, channel_id, message_id, category, warned_at
            FROM alerts
        """
        conditions = []
        params = []
        if category is not None:
            conditions.append("category = %s")
            params.append(category)
        if start is not None:
            conditions.append("warned_at >= %s")
            params.append(start)
        if before is not None:
            conditions.append("warned_at < %s")
            params.append(before)
        if conditions:
            query += " WHERE " + " AND ".join(conditions)
        query += " ORDER BY warned_at DESC, warning_id DESC LIMIT %s OFFSET %s"
        with closing(mysql.connector.connect(**self.options)) as conn, closing(conn.cursor(dictionary=True)) as cursor:
            cursor.execute(query, (*params, limit, offset))
            return [
                {
                    "id": str(row["warning_id"]),
                    "channelId": str(row["channel_id"]),
                    "category": row["category"],
                    "warnedAt": row["warned_at"].replace(tzinfo=timezone.utc).isoformat(),
                    "messageUrl": (
                        f"https://discord.com/channels/{row['guild_id']}/"
                        f"{row['channel_id']}/{row['message_id']}"
                    ),
                }
                for row in cursor
            ]

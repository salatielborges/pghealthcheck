import aiosqlite
import json
import os
from datetime import datetime, timezone
from app.config import settings


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()

DB_PATH = os.path.join(settings.data_dir, "healthcheck.db")


async def init_db():
    os.makedirs(settings.data_dir, exist_ok=True)
    async with aiosqlite.connect(DB_PATH) as db:
        # Conexões salvas: sem senha — usuário informa na hora
        await db.execute("""
            CREATE TABLE IF NOT EXISTS connections (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                host TEXT NOT NULL,
                port INTEGER NOT NULL DEFAULT 5432,
                database TEXT NOT NULL,
                user_name TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
        """)
        # Auditorias: senha NÃO é persistida
        await db.execute("""
            CREATE TABLE IF NOT EXISTS audits (
                audit_id TEXT PRIMARY KEY,
                status TEXT NOT NULL DEFAULT 'pending',
                phase TEXT,
                current_script TEXT,
                scripts_done INTEGER NOT NULL DEFAULT 0,
                scripts_total INTEGER NOT NULL DEFAULT 30,
                message TEXT,
                connection_name TEXT,
                host TEXT NOT NULL,
                port INTEGER NOT NULL,
                database TEXT NOT NULL,
                user_name TEXT NOT NULL,
                thresholds_json TEXT NOT NULL DEFAULT '{}',
                started_at TEXT,
                finished_at TEXT,
                error TEXT,
                result_json TEXT
            )
        """)
        # Migração: adiciona coluna connection_name se não existir (bancos já criados)
        try:
            await db.execute("ALTER TABLE audits ADD COLUMN connection_name TEXT")
        except Exception:
            pass  # coluna já existe
        # Auditorias presas em running/pending ao reiniciar o backend ficam
        # órfãs (a background task morreu). Marca como failed imediatamente.
        await db.execute("""
            UPDATE audits
            SET status = 'failed',
                error  = 'Backend reiniciado enquanto a auditoria estava em execução',
                finished_at = ?
            WHERE status IN ('running', 'pending')
        """, (_now(),))
        await db.commit()


async def create_connection(name: str, host: str, port: int,
                             database: str, user: str) -> int:
    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute(
            "INSERT INTO connections (name, host, port, database, user_name, created_at) VALUES (?,?,?,?,?,?)",
            (name, host, port, database, user, _now())
        )
        await db.commit()
        return cur.lastrowid


async def list_connections():
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT * FROM connections ORDER BY created_at DESC") as cur:
            return [dict(row) for row in await cur.fetchall()]


async def get_connection(conn_id: int):
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT * FROM connections WHERE id=?", (conn_id,)) as cur:
            row = await cur.fetchone()
            return dict(row) if row else None


async def delete_connection(conn_id: int):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("DELETE FROM connections WHERE id=?", (conn_id,))
        await db.commit()


async def create_audit(audit_id: str, host: str, port: int, database: str,
                        user: str, thresholds: dict, connection_name: str = None):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            """INSERT INTO audits
               (audit_id, status, connection_name, host, port, database, user_name, thresholds_json, started_at)
               VALUES (?,?,?,?,?,?,?,?,?)""",
            (audit_id, "pending", connection_name, host, port, database, user,
             json.dumps(thresholds), _now())
        )
        await db.commit()


async def update_audit_progress(audit_id: str, **kwargs):
    if not kwargs:
        return
    fields = ", ".join(f"{k}=?" for k in kwargs)
    values = list(kwargs.values()) + [audit_id]
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(f"UPDATE audits SET {fields} WHERE audit_id=?", values)
        await db.commit()


async def get_audit(audit_id: str):
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT * FROM audits WHERE audit_id=?", (audit_id,)) as cur:
            row = await cur.fetchone()
            if row:
                d = dict(row)
                if d.get("thresholds_json"):
                    d["thresholds"] = json.loads(d["thresholds_json"])
                if d.get("result_json"):
                    d["result"] = json.loads(d["result_json"])
                return d
    return None


async def list_audits():
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(
            "SELECT audit_id, status, connection_name, host, database, started_at, finished_at FROM audits ORDER BY started_at DESC LIMIT 50"
        ) as cur:
            return [dict(row) for row in await cur.fetchall()]

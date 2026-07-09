"""
Orquestrador principal das 3 fases de auditoria.
Executado como background task pelo FastAPI.
"""
import json
from datetime import datetime, timezone

from app import storage
from app.database import get_connection
from app.services.phase1 import run_phase1
from app.services.phase2 import run_phase2
from app.services.phase3 import run_phase3
from app.services.generator import save_all

# Set com audit_ids marcados para cancelar
_cancel_requests: set[str] = set()


def request_cancel(audit_id: str):
    _cancel_requests.add(audit_id)


def is_cancelled(audit_id: str) -> bool:
    return audit_id in _cancel_requests


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


async def run_audit(audit_id: str, host: str, port: int, database: str,
                    user: str, password: str, thresholds: dict):

    async def progress(script: str, done: int, total: int, phase: str):
        await storage.update_audit_progress(
            audit_id,
            status="running",
            phase=phase,
            current_script=script,
            scripts_done=done,
            scripts_total=total,
            message=f"[{done}/{total}] {script}",
        )

    async def check_cancel():
        if is_cancelled(audit_id):
            _cancel_requests.discard(audit_id)
            raise CancelledError()

    await storage.update_audit_progress(audit_id, status="running", started_at=_now())
    conn = None
    try:
        conn = await get_connection(host, port, database, user, password)

        # ── Fase 1 ───────────────────────────────────────────────────────
        async def p1_cb(script, done, total):
            await check_cancel()
            await progress(script, done, total, "phase1")

        phase1 = await run_phase1(conn, thresholds, progress_cb=p1_cb)
        await check_cancel()

        # ── Fase 2 ───────────────────────────────────────────────────────
        await progress("starting pgstatindex...", 0, 1, "phase2")
        await check_cancel()

        async def p2_cb(script, done, total):
            await check_cancel()
            await progress(script, done, total, "phase2")

        phase2 = await run_phase2(conn, thresholds, progress_cb=p2_cb)
        await check_cancel()

        # ── Fase 3 ───────────────────────────────────────────────────────
        await progress("starting pgstattuple...", 0, 1, "phase3")
        await check_cancel()

        async def p3_cb(script, done, total):
            await check_cancel()
            await progress(script, done, total, "phase3")

        phase3 = await run_phase3(conn, thresholds, progress_cb=p3_cb)
        await check_cancel()

        # ── Geração ──────────────────────────────────────────────────────
        await progress("generating reports...", 0, 1, "generating")
        summary = save_all(audit_id, phase1, phase2, phase3, thresholds, host, database)

        await storage.update_audit_progress(
            audit_id,
            status="completed",
            phase=None,
            current_script=None,
            message="Completed",
            finished_at=_now(),
            result_json=json.dumps({"summary": summary}, default=str),
        )

    except CancelledError:
        await storage.update_audit_progress(
            audit_id,
            status="cancelled",
            phase=None,
            current_script=None,
            message="Cancelado pelo usuário",
            finished_at=_now(),
        )
    except Exception as e:
        await storage.update_audit_progress(
            audit_id,
            status="failed",
            error=str(e),
            finished_at=_now(),
        )
    finally:
        _cancel_requests.discard(audit_id)
        if conn:
            await conn.close()


class CancelledError(Exception):
    pass

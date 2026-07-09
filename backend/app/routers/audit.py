import uuid
from fastapi import APIRouter, HTTPException, BackgroundTasks
from pydantic import BaseModel, Field
from typing import Optional
from app.models import AuditProgress, AuditStatus, AuditThresholds
from app import storage
from app.services.runner import run_audit, request_cancel
from app.database import get_connection

router = APIRouter()


class AuditRunRequest(BaseModel):
    # Ou informa connection_id (sem senha salva) + senha agora
    connection_id: Optional[int] = None
    # Ou informa tudo manualmente
    host: Optional[str] = None
    port: Optional[int] = 5432
    database: Optional[str] = None
    user: Optional[str] = None
    # Senha sempre obrigatória — nunca persiste
    password: str = Field(..., min_length=1, description="Senha do banco PostgreSQL (nunca armazenada)")
    thresholds: AuditThresholds = AuditThresholds()


@router.get("")
async def list_audits():
    return await storage.list_audits()


@router.post("/run", status_code=202)
async def run(body: AuditRunRequest, background_tasks: BackgroundTasks):
    host, port, database, user = await _resolve_connection(body)

    audit_id = str(uuid.uuid4())
    connection_name = None
    if body.connection_id:
        conn_row = await storage.get_connection(body.connection_id)
        if conn_row:
            connection_name = conn_row.get("name")

    await storage.create_audit(
        audit_id=audit_id,
        host=host,
        port=port,
        database=database,
        user=user,
        thresholds=body.thresholds.model_dump(),
        connection_name=connection_name,
    )
    # Senha passa apenas para o runner em memória, nunca ao storage
    background_tasks.add_task(
        run_audit, audit_id, host, port, database, user,
        body.password, body.thresholds.model_dump()
    )
    return {"audit_id": audit_id, "status": "pending"}


@router.get("/{audit_id}/status", response_model=AuditProgress)
async def get_status(audit_id: str):
    row = await storage.get_audit(audit_id)
    if not row:
        raise HTTPException(status_code=404, detail="Audit not found")
    return AuditProgress(
        audit_id=audit_id,
        status=AuditStatus(row["status"]),
        phase=row.get("phase"),
        current_script=row.get("current_script"),
        scripts_done=row.get("scripts_done", 0),
        scripts_total=row.get("scripts_total", 30),
        message=row.get("message"),
        started_at=row.get("started_at"),
        finished_at=row.get("finished_at"),
        error=row.get("error"),
    )


@router.get("/{audit_id}")
async def get_audit(audit_id: str):
    row = await storage.get_audit(audit_id)
    if not row:
        raise HTTPException(status_code=404, detail="Audit not found")
    return {
        "audit_id": audit_id,
        "status": row["status"],
        "host": row["host"],
        "database": row["database"],
        "connection_name": row.get("connection_name"),
        "started_at": row.get("started_at"),
        "finished_at": row.get("finished_at"),
        "error": row.get("error"),
        "result": row.get("result"),
    }


@router.post("/preflight")
async def preflight(body: AuditRunRequest):
    """Verifica conexão e permissões antes de iniciar a auditoria."""
    host, port, database, user = await _resolve_connection(body)
    checks = []
    conn = None

    # 1. Conexão
    try:
        conn = await get_connection(host, port, database, user, body.password, timeout=8.0)
        pg_version = await conn.fetchval("SELECT current_setting('server_version_num')::int")
        version_str = await conn.fetchval("SELECT version()")
        checks.append({"id": "connection", "label": "Conexão com o banco", "ok": True,
                        "detail": version_str.split(",")[0]})
    except Exception as e:
        checks.append({"id": "connection", "label": "Conexão com o banco", "ok": False,
                        "detail": str(e)})
        return {"ok": False, "checks": checks}

    # 2. Versão mínima (PG 13)
    version_ok = pg_version >= 130000
    checks.append({"id": "version", "label": "PostgreSQL 13 ou superior", "ok": version_ok,
                    "detail": f"version_num={pg_version}" if not version_ok else None})

    # 3. Acesso ao pg_catalog
    try:
        count = await conn.fetchval("SELECT count(*) FROM pg_class LIMIT 1")
        checks.append({"id": "catalog", "label": "Acesso ao pg_catalog", "ok": True, "detail": None})
    except Exception as e:
        checks.append({"id": "catalog", "label": "Acesso ao pg_catalog", "ok": False, "detail": str(e)})

    # 4. Acesso ao pg_stat_user_tables
    try:
        await conn.fetchval("SELECT count(*) FROM pg_stat_user_tables")
        checks.append({"id": "pg_stat", "label": "Acesso ao pg_stat_*", "ok": True, "detail": None})
    except Exception as e:
        checks.append({"id": "pg_stat", "label": "Acesso ao pg_stat_*", "ok": False, "detail": str(e)})

    # 5. Extensão pgstattuple
    has_pgstattuple = await conn.fetchval(
        "SELECT count(*) FROM pg_extension WHERE extname = 'pgstattuple'"
    )
    checks.append({"id": "pgstattuple", "label": "Extensão pgstattuple", "ok": bool(has_pgstattuple),
                    "detail": "Fase 2 e 3 serão puladas" if not has_pgstattuple else None})

    # 6. Extensão pg_stat_statements
    has_pgss = await conn.fetchval(
        "SELECT count(*) FROM pg_extension WHERE extname = 'pg_stat_statements'"
    )
    checks.append({"id": "pg_stat_statements", "label": "Extensão pg_stat_statements", "ok": bool(has_pgss),
                    "detail": "Script 13 (top queries) será pulado" if not has_pgss else None})

    # 7. Permissão de leitura numa tabela do schema pg_catalog
    try:
        await conn.fetchval("SELECT count(*) FROM pg_stat_archiver")
        checks.append({"id": "pg_stat_archiver", "label": "Acesso ao pg_stat_archiver", "ok": True, "detail": None})
    except Exception as e:
        checks.append({"id": "pg_stat_archiver", "label": "Acesso ao pg_stat_archiver", "ok": False,
                        "detail": "Script de archive WAL será limitado"})

    await conn.close()

    all_critical_ok = all(c["ok"] for c in checks if c["id"] in ("connection", "catalog", "pg_stat"))
    return {"ok": all_critical_ok, "checks": checks}


@router.post("/{audit_id}/cancel", status_code=202)
async def cancel_audit(audit_id: str):
    row = await storage.get_audit(audit_id)
    if not row:
        raise HTTPException(status_code=404, detail="Audit not found")
    if row["status"] not in ("running", "pending"):
        raise HTTPException(status_code=409, detail=f"Audit already {row['status']}")
    request_cancel(audit_id)
    return {"audit_id": audit_id, "message": "Cancelamento solicitado"}


async def _resolve_connection(body: AuditRunRequest):
    if body.connection_id:
        conn = await storage.get_connection(body.connection_id)
        if not conn:
            raise HTTPException(status_code=404, detail="Connection not found")
        return conn["host"], conn["port"], conn["database"], conn["user_name"]
    if not body.host or not body.database or not body.user:
        raise HTTPException(status_code=400, detail="Informe connection_id ou host/database/user")
    return body.host, body.port, body.database, body.user

import os
from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse, HTMLResponse, PlainTextResponse, Response
from app import storage
from app.config import settings

router = APIRouter()

OUTPUT_DIR = os.path.join(settings.data_dir, "reports")


def _report_path(audit_id: str, ext: str) -> str:
    return os.path.join(OUTPUT_DIR, audit_id, f"report.{ext}")


async def _require_completed(audit_id: str):
    row = await storage.get_audit(audit_id)
    if not row:
        raise HTTPException(status_code=404, detail="Audit not found")
    if row["status"] != "completed":
        raise HTTPException(status_code=409, detail=f"Audit status: {row['status']}")
    return row


@router.get("/{audit_id}/html", response_class=HTMLResponse)
async def get_html(audit_id: str):
    await _require_completed(audit_id)
    path = _report_path(audit_id, "html")
    if not os.path.exists(path):
        raise HTTPException(status_code=404, detail="Report file not found")
    with open(path, "r", encoding="utf-8") as f:
        return HTMLResponse(content=f.read())


@router.get("/{audit_id}/csv")
async def get_csv(audit_id: str):
    await _require_completed(audit_id)
    path = _report_path(audit_id, "csv")
    if not os.path.exists(path):
        raise HTTPException(status_code=404, detail="Report file not found")
    return FileResponse(path, media_type="text/csv", filename=f"report_{audit_id[:8]}.csv")


@router.get("/{audit_id}/reindex.sql", response_class=PlainTextResponse)
async def get_reindex(audit_id: str):
    await _require_completed(audit_id)
    path = _report_path(audit_id, "reindex.sql")
    if not os.path.exists(path):
        return PlainTextResponse("-- No reindex recommendations\n")
    with open(path, "r", encoding="utf-8") as f:
        return PlainTextResponse(f.read(), media_type="text/plain")


@router.get("/{audit_id}/vacuum.sql", response_class=PlainTextResponse)
async def get_vacuum(audit_id: str):
    await _require_completed(audit_id)
    path = _report_path(audit_id, "vacuum.sql")
    if not os.path.exists(path):
        return PlainTextResponse("-- No vacuum recommendations\n")
    with open(path, "r", encoding="utf-8") as f:
        return PlainTextResponse(f.read(), media_type="text/plain")


@router.get("/{audit_id}/analyze.sql", response_class=PlainTextResponse)
async def get_analyze(audit_id: str):
    await _require_completed(audit_id)
    path = _report_path(audit_id, "analyze.sql")
    if not os.path.exists(path):
        return PlainTextResponse("-- No analyze recommendations\n")
    with open(path, "r", encoding="utf-8") as f:
        return PlainTextResponse(f.read(), media_type="text/plain")


@router.get("/{audit_id}/summary")
async def get_summary(audit_id: str):
    row = await _require_completed(audit_id)
    result = row.get("result") or {}
    return result.get("summary", {})


@router.get("/{audit_id}/health")
async def get_health(audit_id: str):
    """Retorna só o nível de saúde (healthy/warning/critical) e contagem de issues.
    Usado pelo dashboard sem carregar o report.json inteiro."""
    row = await _require_completed(audit_id)
    path = _report_path(audit_id, "json")
    if not os.path.exists(path):
        return {"level": "unknown", "issues": 0}

    import json
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)

    summary = data.get("summary") or {}
    phase2 = data.get("phase2") or []

    issues_critical = 0
    issues_warning = 0

    if (summary.get("invalid_indexes") or 0) > 0:
        issues_critical += 1
    cache_hit = float(summary.get("cache_hit_ratio_pct") or 0)
    if cache_hit > 0 and cache_hit < 90:
        issues_critical += 1
    elif 90 <= cache_hit < 95:
        issues_warning += 1
    if (summary.get("deadlocks") or 0) > 0:
        issues_critical += 1
    max_xid = int(summary.get("max_xid_age") or 0)
    if max_xid > 1_500_000_000:
        issues_critical += 1
    elif max_xid > 1_000_000_000:
        issues_warning += 1
    if (summary.get("archive_failures") or 0) > 0:
        issues_critical += 1
    if (summary.get("inactive_replication_slots") or 0) > 0:
        issues_critical += 1

    high_bloat = [r for r in phase2 if isinstance(r, dict) and not r.get("error") and (r.get("bloat_pct") or 0) >= 50]
    mod_bloat = [r for r in phase2 if isinstance(r, dict) and not r.get("error") and 30 <= (r.get("bloat_pct") or 0) < 50]
    if high_bloat:
        issues_critical += 1
    elif mod_bloat:
        issues_warning += 1

    if (summary.get("tables_never_analyzed") or 0) > 0:
        issues_warning += 1
    if (summary.get("unused_indexes") or 0) > 20:
        issues_warning += 1

    if issues_critical > 0:
        level = "critical"
    elif issues_warning > 0:
        level = "warning"
    else:
        level = "healthy"

    return {"level": level, "critical": issues_critical, "warning": issues_warning}


@router.get("/{audit_id}/pdf")
async def get_pdf(audit_id: str):
    row = await _require_completed(audit_id)
    path = _report_path(audit_id, "json")
    if not os.path.exists(path):
        raise HTTPException(status_code=404, detail="Report JSON not found")

    import json
    from app.services.pdf_generator import generate_pdf

    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)

    data["host"] = row.get("host")
    data["database"] = row.get("database")
    data["started_at"] = row.get("started_at")
    data["finished_at"] = row.get("finished_at")

    pdf_bytes = generate_pdf(data)
    filename = f"pgaudit_{(row.get('database') or audit_id[:8]).replace('/', '_')}.pdf"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/{audit_id}/json")
async def get_full_report(audit_id: str):
    row = await _require_completed(audit_id)
    path = _report_path(audit_id, "json")
    if not os.path.exists(path):
        raise HTTPException(status_code=404, detail="Report JSON not found")
    import json
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    # Inclui metadados do audit junto
    data["host"] = row.get("host")
    data["database"] = row.get("database")
    data["started_at"] = row.get("started_at")
    data["finished_at"] = row.get("finished_at")
    return data

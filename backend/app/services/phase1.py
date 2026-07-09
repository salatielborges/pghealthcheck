"""
Phase 1 — Inventário rápido via pg_catalog e pg_stat_*.
Executa os scripts 01–06, 09–20, 23–29 sem usar pgstatindex/pgstattuple.
"""
import os
import asyncpg
from typing import Any

SQL_DIR = os.path.join(os.path.dirname(__file__), "..", "..", "sql")

# Scripts executados na fase 1 (rápidos, apenas catálogo)
PHASE1_SCRIPTS = [
    "01_inventory.sql",
    "02_config.sql",
    "03_extensions.sql",
    "04_database.sql",
    "05_tables.sql",
    "06_indexes.sql",
    "09_bloat.sql",
    "10_vacuum.sql",
    "11_autovacuum.sql",
    "12_statistics.sql",
    "13_pg_stat_statements.sql",
    "14_checkpoint.sql",
    "15_wal.sql",
    "16_archive.sql",
    "17_backup.sql",
    "18_locks.sql",
    "19_wait_events.sql",
    "20_replication.sql",
    "21_reindex_recommendation.sql",
    "22_analyze_recommendation.sql",
    "23_unused_indexes.sql",
    "24_duplicate_indexes.sql",
    "25_missing_indexes.sql",
    "26_partitioning.sql",
    "27_toast.sql",
    "28_xid.sql",
    "29_multixact.sql",
    "30_report.sql",
]


def _load_sql(filename: str, params: dict) -> str:
    path = os.path.join(SQL_DIR, filename)
    with open(path, "r", encoding="utf-8") as f:
        sql = f.read()
    # substituição simples de placeholders :param
    for key, value in params.items():
        sql = sql.replace(f":{key}", str(value))
    return sql


def _rows_to_dicts(records: list[asyncpg.Record]) -> list[dict]:
    return [dict(r) for r in records]


async def run_phase1(conn: asyncpg.Connection, thresholds: dict,
                     progress_cb=None) -> dict[str, Any]:
    params = {
        "top_n": thresholds.get("top_n", 50),
        "dead_tuple_threshold": thresholds.get("dead_tuple_threshold", 10000),
        "unused_index_min_size_bytes": thresholds.get("unused_index_min_size_mb", 10) * 1024 * 1024,
        "seq_scan_min": 1000,
    }

    results: dict[str, Any] = {}
    total = len(PHASE1_SCRIPTS)

    for idx, script_name in enumerate(PHASE1_SCRIPTS):
        if progress_cb:
            await progress_cb(script_name, idx, total)

        key = script_name.replace(".sql", "")
        sql = _load_sql(script_name, params)

        # Scripts com múltiplos statements (13_pg_stat_statements tem verificação de extensão)
        if script_name == "13_pg_stat_statements.sql":
            results[key] = await _run_pg_stat_statements(conn, params)
            continue

        try:
            # Remove linhas de comentário de cada statement antes de avaliar
            def _strip_comments(s):
                lines = [line for line in s.splitlines() if not line.strip().startswith("--")]
                return "\n".join(lines).strip()

            statements = [_strip_comments(s) for s in sql.split(";")]
            statements = [s for s in statements if s]
            last_result = []
            for stmt in statements:
                rows = await conn.fetch(stmt)
                last_result = _rows_to_dicts(rows)
            results[key] = last_result
        except Exception as e:
            results[key] = {"error": str(e)}

    return results


async def _run_pg_stat_statements(conn: asyncpg.Connection, params: dict) -> list[dict]:
    check = await conn.fetchval(
        "SELECT count(*) FROM pg_extension WHERE extname = 'pg_stat_statements'"
    )
    if not check:
        return [{"error": "pg_stat_statements not installed"}]
    try:
        sql = _load_sql("13_pg_stat_statements.sql", params)
        # pega somente o último SELECT (o que faz a query de fato)
        stmts = [s.strip() for s in sql.split(";") if "pg_stat_statements" in s
                 and s.strip().startswith("SELECT") and "extname" not in s]
        if stmts:
            rows = await conn.fetch(stmts[0])
            return _rows_to_dicts(rows)
    except Exception as e:
        return [{"error": str(e)}]
    return []

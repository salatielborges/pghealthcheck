"""
Phase 3 — pgstattuple() nas tabelas mais bloated (top N por dead_tuple_pct).
Requer extensão pgstattuple instalada.
"""
import asyncpg
from typing import Any


async def get_top_bloated_tables(conn: asyncpg.Connection, top_n: int) -> list[dict]:
    rows = await conn.fetch("""
        SELECT
            schemaname  AS schema_name,
            relname     AS table_name,
            n_dead_tup,
            n_live_tup,
            CASE WHEN n_live_tup > 0
                 THEN round(100.0 * n_dead_tup / n_live_tup, 2)
                 ELSE 0 END AS dead_ratio_pct
        FROM pg_stat_user_tables
        WHERE n_live_tup > 0
        ORDER BY n_dead_tup DESC
        LIMIT $1
    """, top_n)
    return [dict(r) for r in rows]


async def run_phase3(conn: asyncpg.Connection, thresholds: dict,
                     progress_cb=None) -> list[dict[str, Any]]:
    top_n = thresholds.get("pgstattuple_top_n", 50)
    tables = await get_top_bloated_tables(conn, top_n)

    results = []
    total = len(tables)

    for idx, table_info in enumerate(tables):
        schema = table_info["schema_name"]
        name = table_info["table_name"]
        full_name = f'"{schema}"."{name}"'

        if progress_cb:
            await progress_cb(f"pgstattuple {full_name}", idx, total)

        try:
            rows = await conn.fetch(f"SELECT * FROM pgstattuple({full_name!r})")
            if rows:
                stats = dict(rows[0])
                stats.update({
                    "schema_name": schema,
                    "table_name": name,
                    "dead_tuple_count_stat": table_info["n_dead_tup"],
                    "live_tuple_count_stat": table_info["n_live_tup"],
                })
                results.append(stats)
        except Exception as e:
            results.append({
                "schema_name": schema,
                "table_name": name,
                "error": str(e),
            })

    return results

"""
Phase 2 — pgstatindex() em índices maiores que o threshold configurado.
Requer extensão pgstattuple instalada no banco auditado.
"""
import asyncpg
from typing import Any


async def check_pgstattuple_extension(conn: asyncpg.Connection) -> bool:
    count = await conn.fetchval(
        "SELECT count(*) FROM pg_extension WHERE extname = 'pgstattuple'"
    )
    return bool(count)


async def get_large_indexes(conn: asyncpg.Connection, min_size_bytes: int) -> list[dict]:
    rows = await conn.fetch("""
        SELECT
            n.nspname   AS schema_name,
            i.relname   AS index_name,
            am.amname   AS index_type,
            pg_relation_size(i.oid) AS index_size_bytes
        FROM pg_index ix
        JOIN pg_class i ON i.oid = ix.indexrelid
        JOIN pg_class t ON t.oid = ix.indrelid
        JOIN pg_namespace n ON n.oid = t.relnamespace
        JOIN pg_am am ON am.oid = i.relam
        WHERE n.nspname NOT IN ('pg_catalog', 'information_schema', 'pg_toast')
          AND ix.indisvalid
          AND am.amname = 'btree'
          AND pg_relation_size(i.oid) >= $1
        ORDER BY pg_relation_size(i.oid) DESC
    """, min_size_bytes)
    return [dict(r) for r in rows]


async def run_phase2(conn: asyncpg.Connection, thresholds: dict,
                     progress_cb=None) -> list[dict[str, Any]]:
    has_ext = await check_pgstattuple_extension(conn)
    if not has_ext:
        return [{"error": "pgstattuple extension not installed — skipping pgstatindex"}]

    min_size_bytes = thresholds.get("pgstatindex_min_size_mb", 512) * 1024 * 1024
    indexes = await get_large_indexes(conn, min_size_bytes)

    results = []
    total = len(indexes)

    for idx, index_info in enumerate(indexes):
        schema = index_info["schema_name"]
        name = index_info["index_name"]
        full_name = f'"{schema}"."{name}"'

        if progress_cb:
            await progress_cb(f"pgstatindex {full_name}", idx, total)

        try:
            rows = await conn.fetch(f"SELECT * FROM pgstatindex({full_name!r})")
            if rows:
                stats = dict(rows[0])
                stats.update({
                    "schema_name": schema,
                    "index_name": name,
                    "index_size_bytes": index_info["index_size_bytes"],
                    "index_type": index_info["index_type"],
                    # Estimativa de tamanho pós-REINDEX
                    "estimated_size_after_reindex": int(
                        index_info["index_size_bytes"] *
                        (1 - (stats.get("avg_leaf_density", 100) - 90) / 100)
                    ) if stats.get("avg_leaf_density") else None,
                    "bloat_pct": round(
                        100.0 - stats.get("avg_leaf_density", 100), 2
                    ) if stats.get("avg_leaf_density") else None,
                })
                results.append(stats)
        except Exception as e:
            results.append({
                "schema_name": schema,
                "index_name": name,
                "error": str(e),
            })

    return results

-- 09_bloat.sql — Estimativa de bloat via pg_catalog (rápido, sem extensão)
-- Baseado na fórmula clássica de estimativa de bloat do PostgreSQL
WITH constants AS (
    SELECT
        current_setting('block_size')::int AS bs,
        23 AS hdr,
        8  AS ma
),
no_stats AS (
    SELECT
        table_schema,
        table_name,
        hdr + ma - CASE WHEN hdr % ma = 0 THEN ma ELSE hdr % ma END AS bs2,
        0 AS tpl_data_size
    FROM information_schema.columns
    WHERE table_schema NOT IN ('pg_catalog', 'information_schema')
      AND table_schema NOT LIKE 'pg_toast%'
    GROUP BY table_schema, table_name, hdr, ma
),
null_headers AS (
    SELECT
        s.schemaname AS table_schema,
        s.tablename  AS table_name,
        count(*)     AS cols
    FROM pg_stats s
    GROUP BY s.schemaname, s.tablename
),
table_stats AS (
    SELECT
        ns.nspname                              AS table_schema,
        cl.relname                              AS table_name,
        cl.reltuples                            AS row_count,
        cl.relpages                             AS page_count,
        c.bs,
        COALESCE(
            (
                SELECT SUM(
                    CASE WHEN s.null_frac <> 0
                         THEN 1 ELSE 0 END
                )
                FROM pg_stats s
                WHERE s.schemaname = ns.nspname AND s.tablename = cl.relname
            ), 0
        )                                       AS null_col_count
    FROM pg_class cl
    JOIN pg_namespace ns ON ns.oid = cl.relnamespace,
    constants c
    WHERE cl.relkind = 'r'
      AND ns.nspname NOT IN ('pg_catalog', 'information_schema')
),
bloat_estimate AS (
    SELECT
        table_schema,
        table_name,
        page_count,
        row_count,
        bs,
        GREATEST(
            ceil(row_count / ((bs - 20 - null_col_count * 0.125) / GREATEST(8, 1))),
            0
        )::bigint                               AS expected_pages
    FROM table_stats
    WHERE row_count > 0
)
SELECT
    table_schema                                AS schema_name,
    table_name,
    page_count                                  AS actual_pages,
    expected_pages,
    GREATEST(page_count - expected_pages, 0)    AS bloat_pages,
    bs,
    pg_size_pretty(GREATEST(page_count - expected_pages, 0) * bs::bigint) AS bloat_size,
    GREATEST(page_count - expected_pages, 0) * bs::bigint AS bloat_bytes,
    CASE WHEN page_count > 0
         THEN round(100.0 * GREATEST(page_count - expected_pages, 0) / page_count, 2)
         ELSE 0 END                             AS bloat_pct
FROM bloat_estimate
WHERE page_count > 0
ORDER BY bloat_bytes DESC
LIMIT :top_n;

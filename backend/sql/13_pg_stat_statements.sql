-- 13_pg_stat_statements.sql — Top queries por tempo total (requer pg_stat_statements)
-- Retorna vazio se a extensão não estiver instalada
SELECT
    CASE WHEN EXISTS (
        SELECT 1 FROM pg_extension WHERE extname = 'pg_stat_statements'
    ) THEN 'installed' ELSE 'not_installed' END AS extension_status;

-- Query executada somente se extensão existir (controlado pelo runner)
SELECT
    queryid::text                                   AS query_id,
    left(query, 200)                                AS query_snippet,
    calls,
    round(total_exec_time::numeric, 2)              AS total_exec_ms,
    round(mean_exec_time::numeric, 2)               AS mean_exec_ms,
    round(stddev_exec_time::numeric, 2)             AS stddev_exec_ms,
    round(min_exec_time::numeric, 2)                AS min_exec_ms,
    round(max_exec_time::numeric, 2)                AS max_exec_ms,
    rows,
    shared_blks_hit,
    shared_blks_read,
    shared_blks_dirtied,
    shared_blks_written,
    local_blks_hit,
    local_blks_read,
    temp_blks_read,
    temp_blks_written,
    blk_read_time,
    blk_write_time,
    round(100.0 * shared_blks_hit /
        NULLIF(shared_blks_hit + shared_blks_read, 0), 2) AS cache_hit_pct
FROM pg_stat_statements
WHERE query NOT LIKE '%pg_stat_statements%'
ORDER BY total_exec_time DESC
LIMIT :top_n;

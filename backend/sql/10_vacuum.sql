-- 10_vacuum.sql — Histórico de vacuum/analyze por tabela
SELECT
    schemaname                      AS schema_name,
    relname                         AS table_name,
    n_live_tup                      AS live_tuples,
    n_dead_tup                      AS dead_tuples,
    CASE WHEN n_live_tup > 0
         THEN round(100.0 * n_dead_tup / n_live_tup, 2)
         ELSE NULL END              AS dead_ratio_pct,
    last_vacuum,
    last_autovacuum,
    last_analyze,
    last_autoanalyze,
    vacuum_count,
    autovacuum_count,
    analyze_count,
    autoanalyze_count,
    n_mod_since_analyze,
    CASE
        WHEN last_autovacuum IS NULL AND last_vacuum IS NULL THEN 'never'
        WHEN COALESCE(last_autovacuum, last_vacuum) < now() - interval '7 days' THEN 'overdue'
        WHEN COALESCE(last_autovacuum, last_vacuum) < now() - interval '2 days' THEN 'warning'
        ELSE 'ok'
    END                             AS vacuum_status
FROM pg_stat_user_tables
ORDER BY n_dead_tup DESC
LIMIT :top_n;

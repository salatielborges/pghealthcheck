-- 12_statistics.sql — Estatísticas de tabelas (pg_stat_user_tables)
SELECT
    schemaname                      AS schema_name,
    relname                         AS table_name,
    seq_scan,
    seq_tup_read,
    idx_scan,
    idx_tup_fetch,
    n_tup_ins                       AS rows_inserted,
    n_tup_upd                       AS rows_updated,
    n_tup_del                       AS rows_deleted,
    n_tup_hot_upd                   AS rows_hot_updated,
    n_live_tup                      AS live_tuples,
    n_dead_tup                      AS dead_tuples,
    n_mod_since_analyze,
    CASE WHEN (seq_scan + COALESCE(idx_scan, 0)) > 0
         THEN round(100.0 * COALESCE(idx_scan, 0) / (seq_scan + COALESCE(idx_scan, 0)), 2)
         ELSE NULL END              AS index_usage_pct,
    stats_reset
FROM pg_stat_user_tables
ORDER BY seq_scan DESC
LIMIT :top_n;

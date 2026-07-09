-- 25_missing_indexes.sql — Tabelas com muitos seq_scan e sem índice adequado
SELECT
    n.nspname                                           AS schema_name,
    t.relname                                           AS table_name,
    s.seq_scan,
    s.seq_tup_read,
    s.idx_scan,
    s.n_live_tup                                        AS live_tuples,
    pg_size_pretty(pg_relation_size(c.oid))             AS table_size,
    pg_relation_size(c.oid)                             AS table_size_bytes,
    CASE WHEN (s.seq_scan + COALESCE(s.idx_scan, 0)) > 0
         THEN round(100.0 * COALESCE(s.idx_scan, 0) /
              (s.seq_scan + COALESCE(s.idx_scan, 0)), 2)
         ELSE 0 END                                     AS index_usage_pct,
    (SELECT count(*) FROM pg_index ix WHERE ix.indrelid = c.oid) AS index_count
FROM pg_stat_user_tables s
JOIN pg_class c ON c.relname = s.relname
JOIN pg_namespace n ON n.oid = c.relnamespace AND n.nspname = s.schemaname
WHERE s.seq_scan >= :seq_scan_min
  AND COALESCE(s.idx_scan, 0) < s.seq_scan
  AND s.n_live_tup > 1000
ORDER BY s.seq_scan DESC
LIMIT :top_n;

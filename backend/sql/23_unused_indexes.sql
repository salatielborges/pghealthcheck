-- 23_unused_indexes.sql — Índices com zero ou pouquíssimos usos
SELECT
    n.nspname                                           AS schema_name,
    t.relname                                           AS table_name,
    i.relname                                           AS index_name,
    pg_size_pretty(pg_relation_size(i.oid))             AS index_size,
    pg_relation_size(i.oid)                             AS index_size_bytes,
    ix.indisprimary                                     AS is_primary,
    ix.indisunique                                      AS is_unique,
    COALESCE(s.idx_scan, 0)                             AS idx_scan,
    COALESCE(s.idx_tup_read, 0)                         AS idx_tup_read,
    pg_get_indexdef(ix.indexrelid)                      AS index_def,
    -- contagem de seq_scan na tabela (contexto)
    (SELECT seq_scan FROM pg_stat_user_tables st WHERE st.relid = ix.indrelid) AS table_seq_scans
FROM pg_index ix
JOIN pg_class i ON i.oid = ix.indexrelid
JOIN pg_class t ON t.oid = ix.indrelid
JOIN pg_namespace n ON n.oid = t.relnamespace
LEFT JOIN pg_stat_user_indexes s ON s.indexrelid = ix.indexrelid
WHERE n.nspname NOT IN ('pg_catalog', 'information_schema', 'pg_toast')
  AND NOT ix.indisprimary
  AND NOT ix.indisunique
  AND COALESCE(s.idx_scan, 0) = 0
  AND pg_relation_size(i.oid) >= :unused_index_min_size_bytes
ORDER BY pg_relation_size(i.oid) DESC
LIMIT :top_n;

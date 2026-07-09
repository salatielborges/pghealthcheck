-- 21_reindex_recommendation.sql — Índices candidatos a REINDEX
-- Inclui: inválidos, não prontos, e grandes com bloat estimado alto (via pg_catalog)
SELECT
    n.nspname                                       AS schema_name,
    t.relname                                       AS table_name,
    i.relname                                       AS index_name,
    am.amname                                       AS index_type,
    pg_size_pretty(pg_relation_size(i.oid))         AS index_size,
    pg_relation_size(i.oid)                         AS index_size_bytes,
    ix.indisvalid                                   AS is_valid,
    ix.indisready                                   AS is_ready,
    s.idx_scan                                      AS idx_scan,
    pg_get_indexdef(ix.indexrelid)                  AS index_def,
    CASE
        WHEN NOT ix.indisvalid      THEN 'INVALID — must rebuild'
        WHEN NOT ix.indisready      THEN 'NOT READY — must rebuild'
        WHEN s.idx_scan = 0
             AND NOT ix.indisprimary
             AND NOT ix.indisunique
             AND pg_relation_size(i.oid) > :unused_index_min_size_bytes
                                    THEN 'UNUSED — consider dropping'
        ELSE 'candidate'
    END                                             AS recommendation
FROM pg_index ix
JOIN pg_class i ON i.oid = ix.indexrelid
JOIN pg_class t ON t.oid = ix.indrelid
JOIN pg_namespace n ON n.oid = t.relnamespace
JOIN pg_am am ON am.oid = i.relam
LEFT JOIN pg_stat_user_indexes s ON s.indexrelid = ix.indexrelid
WHERE n.nspname NOT IN ('pg_catalog', 'information_schema', 'pg_toast')
  AND (
      NOT ix.indisvalid
      OR NOT ix.indisready
      OR (s.idx_scan = 0 AND NOT ix.indisprimary AND NOT ix.indisunique
          AND pg_relation_size(i.oid) > :unused_index_min_size_bytes)
  )
ORDER BY pg_relation_size(i.oid) DESC;

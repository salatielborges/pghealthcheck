-- 06_indexes.sql — Todos os índices com tamanho, uso, tipo, validade
SELECT
    n.nspname                                           AS schema_name,
    t.relname                                           AS table_name,
    i.relname                                           AS index_name,
    ix.indisprimary                                     AS is_primary,
    ix.indisunique                                      AS is_unique,
    ix.indisvalid                                       AS is_valid,
    ix.indisready                                       AS is_ready,
    am.amname                                           AS index_type,
    pg_size_pretty(pg_relation_size(i.oid))             AS index_size,
    pg_relation_size(i.oid)                             AS index_size_bytes,
    s.idx_scan                                          AS idx_scan,
    s.idx_tup_read                                      AS idx_tup_read,
    s.idx_tup_fetch                                     AS idx_tup_fetch,
    pg_get_indexdef(ix.indexrelid)                      AS index_def,
    array_to_string(array_agg(a.attname ORDER BY k.n), ', ') AS columns
FROM pg_index ix
JOIN pg_class i ON i.oid = ix.indexrelid
JOIN pg_class t ON t.oid = ix.indrelid
JOIN pg_namespace n ON n.oid = t.relnamespace
JOIN pg_am am ON am.oid = i.relam
LEFT JOIN pg_stat_user_indexes s ON s.indexrelid = ix.indexrelid
LEFT JOIN LATERAL unnest(ix.indkey) WITH ORDINALITY AS k(attnum, n) ON true
LEFT JOIN pg_attribute a ON a.attrelid = ix.indrelid AND a.attnum = k.attnum AND a.attnum > 0
WHERE n.nspname NOT IN ('pg_catalog', 'information_schema', 'pg_toast')
GROUP BY n.nspname, t.relname, i.relname, ix.indisprimary, ix.indisunique,
         ix.indisvalid, ix.indisready, am.amname, i.oid, s.idx_scan,
         s.idx_tup_read, s.idx_tup_fetch, ix.indexrelid
ORDER BY pg_relation_size(i.oid) DESC;

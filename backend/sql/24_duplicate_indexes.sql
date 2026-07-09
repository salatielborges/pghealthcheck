-- 24_duplicate_indexes.sql — Índices duplicados (mesma tabela + mesmas colunas)
SELECT
    n.nspname                                           AS schema_name,
    t.relname                                           AS table_name,
    array_agg(i.relname ORDER BY pg_relation_size(i.oid) DESC) AS duplicate_indexes,
    array_agg(pg_size_pretty(pg_relation_size(i.oid)) ORDER BY pg_relation_size(i.oid) DESC) AS sizes,
    array_agg(pg_relation_size(i.oid) ORDER BY pg_relation_size(i.oid) DESC) AS size_bytes,
    sum(pg_relation_size(i.oid))                        AS total_wasted_bytes,
    pg_size_pretty(sum(pg_relation_size(i.oid)))        AS total_wasted_size,
    (array_agg(pg_get_indexdef(ix.indexrelid) ORDER BY pg_relation_size(i.oid) DESC))[1] AS index_def
FROM pg_index ix
JOIN pg_class i ON i.oid = ix.indexrelid
JOIN pg_class t ON t.oid = ix.indrelid
JOIN pg_namespace n ON n.oid = t.relnamespace
WHERE n.nspname NOT IN ('pg_catalog', 'information_schema', 'pg_toast')
GROUP BY n.nspname, t.relname, ix.indkey
HAVING count(*) > 1
ORDER BY sum(pg_relation_size(i.oid)) DESC
LIMIT :top_n;

-- 27_toast.sql — Tabelas TOAST e relação com tabela principal
SELECT
    n.nspname                                               AS schema_name,
    c.relname                                               AS table_name,
    pg_size_pretty(pg_relation_size(c.oid))                 AS table_size,
    pg_size_pretty(pg_relation_size(c.reltoastrelid))       AS toast_size,
    pg_relation_size(c.reltoastrelid)                       AS toast_size_bytes,
    pg_size_pretty(pg_total_relation_size(c.oid))           AS total_size,
    CASE WHEN pg_relation_size(c.oid) > 0
         THEN round(100.0 * pg_relation_size(c.reltoastrelid) /
              pg_relation_size(c.oid), 2)
         ELSE NULL END                                      AS toast_ratio_pct
FROM pg_class c
JOIN pg_namespace n ON n.oid = c.relnamespace
WHERE c.relkind = 'r'
  AND c.reltoastrelid != 0
  AND pg_relation_size(c.reltoastrelid) > 1048576  -- >1 MB de TOAST
  AND n.nspname NOT IN ('pg_catalog', 'information_schema')
ORDER BY toast_size_bytes DESC
LIMIT :top_n;

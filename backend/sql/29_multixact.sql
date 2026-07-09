-- 29_multixact.sql — Multixact wraparound risk
SELECT
    n.nspname                                   AS schema_name,
    c.relname                                   AS table_name,
    mxid_age(c.relminmxid)                      AS mxid_age,
    c.relminmxid::text                          AS min_mxid,
    pg_size_pretty(pg_total_relation_size(c.oid)) AS total_size,
    CASE
        WHEN mxid_age(c.relminmxid) > 1800000000  THEN 'CRITICAL'
        WHEN mxid_age(c.relminmxid) > 1500000000  THEN 'WARNING'
        WHEN mxid_age(c.relminmxid) > 1000000000  THEN 'ATTENTION'
        ELSE 'OK'
    END                                         AS mxid_status
FROM pg_class c
JOIN pg_namespace n ON n.oid = c.relnamespace
WHERE c.relkind IN ('r', 't')
  AND n.nspname NOT IN ('pg_catalog', 'information_schema')
ORDER BY mxid_age(c.relminmxid) DESC
LIMIT :top_n;

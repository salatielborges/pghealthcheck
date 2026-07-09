-- 28_xid.sql — Transaction ID wraparound: age, relfrozenxid
-- XID wraparound ocorre quando age(relfrozenxid) > 2 bilhões
SELECT
    n.nspname                                   AS schema_name,
    c.relname                                   AS table_name,
    c.relkind,
    age(c.relfrozenxid)                         AS xid_age,
    c.relfrozenxid::text                        AS frozen_xid,
    pg_size_pretty(pg_total_relation_size(c.oid)) AS total_size,
    CASE
        WHEN age(c.relfrozenxid) > 1800000000  THEN 'CRITICAL — wraparound imminent'
        WHEN age(c.relfrozenxid) > 1500000000  THEN 'WARNING — run VACUUM FREEZE soon'
        WHEN age(c.relfrozenxid) > 1000000000  THEN 'ATTENTION — monitor closely'
        ELSE 'OK'
    END                                         AS xid_status
FROM pg_class c
JOIN pg_namespace n ON n.oid = c.relnamespace
WHERE c.relkind IN ('r', 't')
  AND n.nspname NOT IN ('pg_catalog', 'information_schema')
ORDER BY age(c.relfrozenxid) DESC
LIMIT :top_n;

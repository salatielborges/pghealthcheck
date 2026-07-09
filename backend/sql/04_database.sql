-- 04_database.sql — Databases: tamanho, conexões, age, collation
SELECT
    d.datname                                           AS database_name,
    pg_size_pretty(pg_database_size(d.datname))         AS size,
    pg_database_size(d.datname)                         AS size_bytes,
    d.datcollate                                        AS collation,
    d.datctype                                          AS ctype,
    d.datconnlimit                                      AS conn_limit,
    (SELECT count(*) FROM pg_stat_activity WHERE datname = d.datname) AS active_connections,
    age(d.datfrozenxid)                                 AS xid_age,
    d.datfrozenxid::text                                AS frozen_xid,
    d.datallowconn                                      AS allow_conn,
    d.datistemplate                                     AS is_template,
    s.numbackends                                       AS backends,
    s.xact_commit                                       AS commits,
    s.xact_rollback                                     AS rollbacks,
    s.blks_read                                         AS blocks_read,
    s.blks_hit                                          AS blocks_hit,
    CASE WHEN (s.blks_read + s.blks_hit) > 0
         THEN round(100.0 * s.blks_hit / (s.blks_read + s.blks_hit), 2)
         ELSE NULL END                                  AS cache_hit_ratio_pct,
    s.tup_returned                                      AS rows_returned,
    s.tup_fetched                                       AS rows_fetched,
    s.tup_inserted                                      AS rows_inserted,
    s.tup_updated                                       AS rows_updated,
    s.tup_deleted                                       AS rows_deleted,
    s.conflicts                                         AS conflicts,
    s.temp_files                                        AS temp_files,
    pg_size_pretty(s.temp_bytes)                        AS temp_bytes_pretty,
    s.deadlocks                                         AS deadlocks,
    s.stats_reset                                       AS stats_reset
FROM pg_database d
LEFT JOIN pg_stat_database s ON s.datname = d.datname
WHERE d.datallowconn
ORDER BY pg_database_size(d.datname) DESC;

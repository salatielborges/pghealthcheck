-- 05_tables.sql — Top tabelas por tamanho, dead tuples, estatísticas
-- Parâmetro: :top_n (padrão 50)
SELECT
    n.nspname                                               AS schema_name,
    c.relname                                               AS table_name,
    pg_size_pretty(pg_total_relation_size(c.oid))           AS total_size,
    pg_total_relation_size(c.oid)                           AS total_size_bytes,
    pg_size_pretty(pg_relation_size(c.oid))                 AS table_size,
    pg_relation_size(c.oid)                                 AS table_size_bytes,
    pg_size_pretty(pg_indexes_size(c.oid))                  AS indexes_size,
    pg_indexes_size(c.oid)                                  AS indexes_size_bytes,
    pg_size_pretty(pg_total_relation_size(c.reltoastrelid)) AS toast_size,
    c.reltuples::bigint                                     AS estimated_rows,
    s.n_live_tup                                            AS live_tuples,
    s.n_dead_tup                                            AS dead_tuples,
    CASE WHEN s.n_live_tup > 0
         THEN round(100.0 * s.n_dead_tup / s.n_live_tup, 2)
         ELSE NULL END                                      AS dead_ratio_pct,
    s.n_mod_since_analyze                                   AS mods_since_analyze,
    s.last_vacuum                                           AS last_vacuum,
    s.last_autovacuum                                       AS last_autovacuum,
    s.last_analyze                                          AS last_analyze,
    s.last_autoanalyze                                      AS last_autoanalyze,
    s.vacuum_count                                          AS vacuum_count,
    s.autovacuum_count                                      AS autovacuum_count,
    s.analyze_count                                         AS analyze_count,
    s.autoanalyze_count                                     AS autoanalyze_count,
    s.seq_scan                                              AS seq_scans,
    s.seq_tup_read                                          AS seq_rows_read,
    s.idx_scan                                              AS index_scans,
    c.relpersistence                                        AS persistence,
    c.relkind                                               AS kind
FROM pg_class c
JOIN pg_namespace n ON n.oid = c.relnamespace
LEFT JOIN pg_stat_user_tables s ON s.relid = c.oid
WHERE c.relkind = 'r'
  AND n.nspname NOT IN ('pg_catalog', 'information_schema', 'pg_toast')
ORDER BY pg_total_relation_size(c.oid) DESC
LIMIT :top_n;

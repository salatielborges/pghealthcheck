-- 26_partitioning.sql — Tabelas particionadas, filhos, tamanhos
SELECT
    n.nspname                                               AS schema_name,
    parent.relname                                          AS parent_table,
    child.relname                                           AS partition_name,
    pg_get_expr(child.relpartbound, child.oid, true)        AS partition_bound,
    pg_size_pretty(pg_relation_size(child.oid))             AS partition_size,
    pg_relation_size(child.oid)                             AS partition_size_bytes,
    pg_size_pretty(pg_total_relation_size(child.oid))       AS total_size_with_idx,
    s.n_live_tup                                            AS live_tuples,
    s.n_dead_tup                                            AS dead_tuples,
    s.last_autovacuum,
    s.last_autoanalyze
FROM pg_inherits inh
JOIN pg_class parent ON parent.oid = inh.inhparent
JOIN pg_class child ON child.oid = inh.inhrelid
JOIN pg_namespace n ON n.oid = parent.relnamespace
LEFT JOIN pg_stat_user_tables s ON s.relid = child.oid
WHERE parent.relkind = 'p'
ORDER BY n.nspname, parent.relname, partition_size_bytes DESC;

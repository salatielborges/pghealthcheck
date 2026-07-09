-- 30_report.sql — Sumário executivo consolidado
SELECT
    -- tamanho total do banco
    pg_database_size(current_database())                    AS db_size_bytes,
    pg_size_pretty(pg_database_size(current_database()))    AS db_size,

    -- total de tabelas e índices
    (SELECT count(*) FROM pg_class c
     JOIN pg_namespace n ON n.oid = c.relnamespace
     WHERE c.relkind = 'r'
       AND n.nspname NOT IN ('pg_catalog','information_schema','pg_toast')
    )                                                       AS total_tables,

    (SELECT count(*) FROM pg_index ix
     JOIN pg_class i ON i.oid = ix.indexrelid
     JOIN pg_class t ON t.oid = ix.indrelid
     JOIN pg_namespace n ON n.oid = t.relnamespace
     WHERE n.nspname NOT IN ('pg_catalog','information_schema','pg_toast')
    )                                                       AS total_indexes,

    -- tamanho total de índices
    (SELECT pg_size_pretty(sum(pg_relation_size(ix.indexrelid)))
     FROM pg_index ix
     JOIN pg_class t ON t.oid = ix.indrelid
     JOIN pg_namespace n ON n.oid = t.relnamespace
     WHERE n.nspname NOT IN ('pg_catalog','information_schema','pg_toast')
    )                                                       AS total_indexes_size,

    -- índices inválidos
    (SELECT count(*) FROM pg_index WHERE NOT indisvalid)    AS invalid_indexes,

    -- índices não usados (idx_scan = 0)
    (SELECT count(*)
     FROM pg_stat_user_indexes
     WHERE idx_scan = 0
    )                                                       AS unused_indexes,

    -- dead tuples totais
    (SELECT sum(n_dead_tup) FROM pg_stat_user_tables)       AS total_dead_tuples,

    -- tabelas nunca analisadas
    (SELECT count(*) FROM pg_stat_user_tables
     WHERE last_analyze IS NULL AND last_autoanalyze IS NULL
    )                                                       AS tables_never_analyzed,

    -- conexões ativas
    (SELECT count(*) FROM pg_stat_activity WHERE state = 'active') AS active_connections,

    -- deadlocks (banco atual)
    (SELECT deadlocks FROM pg_stat_database WHERE datname = current_database()) AS deadlocks,

    -- maior age de XID
    (SELECT max(age(relfrozenxid)) FROM pg_class
     WHERE relkind IN ('r','t')
    )                                                       AS max_xid_age,

    -- replication slots ativos
    (SELECT count(*) FROM pg_replication_slots WHERE active) AS active_replication_slots,

    -- replication slots inativos (risco de acúmulo de WAL)
    (SELECT count(*) FROM pg_replication_slots WHERE NOT active) AS inactive_replication_slots,

    -- archive falhas
    (SELECT failed_count FROM pg_stat_archiver)             AS archive_failures,

    -- cache hit ratio do banco atual
    (SELECT round(100.0 * blks_hit / NULLIF(blks_hit + blks_read, 0), 2)
     FROM pg_stat_database WHERE datname = current_database()
    )                                                       AS cache_hit_ratio_pct,

    -- versão
    version()                                               AS pg_version,
    now()                                                   AS report_generated_at;

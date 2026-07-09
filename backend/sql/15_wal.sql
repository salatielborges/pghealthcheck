-- 15_wal.sql — WAL stats via pg_stat_bgwriter (PG 13 compat — sem pg_stat_wal)
-- pg_stat_wal existe apenas a partir do PG 14
SELECT
    'pg_stat_bgwriter'                      AS source,
    buffers_checkpoint,
    buffers_clean,
    buffers_backend,
    buffers_alloc,
    buffers_backend_fsync,
    checkpoint_write_time,
    checkpoint_sync_time,
    stats_reset,
    -- WAL location atual
    pg_current_wal_lsn()                    AS current_wal_lsn,
    pg_walfile_name(pg_current_wal_lsn())   AS current_wal_file,
    -- Tamanho WAL acumulado desde reset
    pg_size_pretty(buffers_checkpoint * 8192::bigint +
                   buffers_clean * 8192::bigint)    AS approx_wal_written
FROM pg_stat_bgwriter;

-- 14_checkpoint.sql — Checkpoints (pg_stat_bgwriter) + dicas de tuning
SELECT
    checkpoints_timed,
    checkpoints_req,
    CASE WHEN (checkpoints_timed + checkpoints_req) > 0
         THEN round(100.0 * checkpoints_req / (checkpoints_timed + checkpoints_req), 2)
         ELSE 0 END                                     AS forced_checkpoint_pct,
    checkpoint_write_time,
    checkpoint_sync_time,
    buffers_checkpoint,
    buffers_clean,
    maxwritten_clean,
    buffers_backend,
    buffers_backend_fsync,
    buffers_alloc,
    stats_reset,
    -- dica de tuning
    CASE WHEN (checkpoints_timed + checkpoints_req) > 0
         AND round(100.0 * checkpoints_req / (checkpoints_timed + checkpoints_req), 2) > 10
         THEN 'WARNING: >10% forced checkpoints — increase max_wal_size'
         ELSE 'OK'
    END                                                 AS tuning_hint
FROM pg_stat_bgwriter;

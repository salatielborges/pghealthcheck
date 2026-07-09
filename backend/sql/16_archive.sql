-- 16_archive.sql — Status do archive WAL
SELECT
    archived_count,
    last_archived_wal,
    last_archived_time,
    failed_count,
    last_failed_wal,
    last_failed_time,
    stats_reset,
    CASE
        WHEN failed_count > 0 AND last_failed_time > last_archived_time
             THEN 'CRITICAL: archive failing'
        WHEN failed_count > 0
             THEN 'WARNING: archive had failures'
        ELSE 'OK'
    END                 AS archive_status
FROM pg_stat_archiver;

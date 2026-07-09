-- 17_backup.sql — Informações de backup (pg_stat_archiver + configurações)
SELECT
    a.archived_count,
    a.last_archived_wal,
    a.last_archived_time,
    a.failed_count,
    s_am.setting                        AS archive_mode,
    s_ac.setting                        AS archive_command,
    s_wl.setting                        AS wal_level,
    -- Tempo desde último WAL arquivado
    CASE WHEN a.last_archived_time IS NOT NULL
         THEN now() - a.last_archived_time
         ELSE NULL END                  AS time_since_last_archive,
    CASE
        WHEN s_am.setting = 'off'       THEN 'Archive disabled'
        WHEN a.failed_count > 0         THEN 'WARNING: archive failures detected'
        WHEN a.last_archived_time < now() - interval '1 hour'
                                        THEN 'WARNING: no archive in last hour'
        ELSE 'OK'
    END                                 AS backup_status
FROM pg_stat_archiver a,
     pg_settings s_am,
     pg_settings s_ac,
     pg_settings s_wl
WHERE s_am.name = 'archive_mode'
  AND s_ac.name = 'archive_command'
  AND s_wl.name = 'wal_level';

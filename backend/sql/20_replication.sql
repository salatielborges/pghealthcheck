-- 20_replication.sql — Replication slots, lag, standbys (PG 13 compat)
-- Replication slots
SELECT
    slot_name,
    plugin,
    slot_type,
    database,
    active,
    active_pid,
    xmin,
    catalog_xmin,
    restart_lsn,
    confirmed_flush_lsn,
    pg_size_pretty(
        pg_wal_lsn_diff(pg_current_wal_lsn(), restart_lsn)
    )                   AS retained_wal_size
FROM pg_replication_slots
ORDER BY slot_name;

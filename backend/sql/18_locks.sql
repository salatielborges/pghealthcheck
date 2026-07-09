-- 18_locks.sql — Locks ativos e blocking queries
SELECT
    l.pid,
    l.locktype,
    l.relation::regclass::text  AS relation,
    l.mode,
    l.granted,
    a.state,
    a.wait_event_type,
    a.wait_event,
    left(a.query, 150)          AS query,
    a.query_start,
    now() - a.query_start       AS query_age,
    a.usename,
    a.application_name,
    a.client_addr,
    -- quem está bloqueando
    pg_blocking_pids(l.pid)     AS blocked_by
FROM pg_locks l
JOIN pg_stat_activity a ON a.pid = l.pid
WHERE NOT l.granted
   OR l.pid IN (SELECT unnest(pg_blocking_pids(pid)) FROM pg_locks WHERE NOT granted)
ORDER BY query_age DESC NULLS LAST
LIMIT 50;

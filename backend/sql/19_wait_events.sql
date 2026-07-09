-- 19_wait_events.sql — Wait events mais frequentes
SELECT
    wait_event_type,
    wait_event,
    count(*)                AS sessions,
    array_agg(DISTINCT state) AS states,
    array_agg(DISTINCT usename) AS users
FROM pg_stat_activity
WHERE state != 'idle'
  AND pid != pg_backend_pid()
GROUP BY wait_event_type, wait_event
ORDER BY sessions DESC
LIMIT 30;

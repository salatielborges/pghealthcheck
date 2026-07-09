-- 22_analyze_recommendation.sql — Tabelas com estatísticas obsoletas (precisam de ANALYZE)
SELECT
    schemaname                          AS schema_name,
    relname                             AS table_name,
    n_live_tup                          AS live_tuples,
    n_mod_since_analyze                 AS mods_since_analyze,
    CASE WHEN n_live_tup > 0
         THEN round(100.0 * n_mod_since_analyze / n_live_tup, 2)
         ELSE NULL END                  AS modification_pct,
    last_analyze,
    last_autoanalyze,
    analyze_count,
    autoanalyze_count,
    CASE
        WHEN last_analyze IS NULL AND last_autoanalyze IS NULL
             THEN 'NEVER analyzed'
        WHEN COALESCE(last_autoanalyze, last_analyze) < now() - interval '7 days'
             AND n_mod_since_analyze > :dead_tuple_threshold
             THEN 'OVERDUE — high modifications without analyze'
        WHEN COALESCE(last_autoanalyze, last_analyze) < now() - interval '3 days'
             THEN 'WARNING — analyze recommended'
        ELSE 'OK'
    END                                 AS analyze_status
FROM pg_stat_user_tables
WHERE n_mod_since_analyze > 0
ORDER BY n_mod_since_analyze DESC
LIMIT :top_n;

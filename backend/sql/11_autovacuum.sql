-- 11_autovacuum.sql — Autovacuum: configuração e tabelas atrasadas
-- Parte 1: configuração global do autovacuum
SELECT
    name,
    setting,
    unit,
    short_desc
FROM pg_settings
WHERE name LIKE 'autovacuum%'
ORDER BY name;

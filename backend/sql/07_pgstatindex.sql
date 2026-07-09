-- 07_pgstatindex.sql — pgstatindex() por índice (executado individualmente pelo runner)
-- Este script é um template — o runner substitui :schema, :index_name
-- Requer extensão pgstattuple instalada
SELECT
    ':schema.:index_name'::text             AS index_full_name,
    (s).*
FROM pgstatindex(':schema.:index_name') s;

-- 08_pgstattuple.sql — pgstattuple() para tabela (executado individualmente pelo runner)
-- Este script é um template — o runner substitui :schema, :table_name
-- Requer extensão pgstattuple instalada
SELECT
    ':schema.:table_name'::text             AS table_full_name,
    (s).*
FROM pgstattuple(':schema.:table_name') s;

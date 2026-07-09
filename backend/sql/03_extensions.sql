-- 03_extensions.sql — Extensões instaladas e disponíveis
SELECT
    e.extname                           AS extension_name,
    e.extversion                        AS installed_version,
    n.nspname                           AS schema,
    e.extrelocatable                    AS relocatable,
    obj_description(e.oid, 'pg_extension') AS description
FROM pg_extension e
JOIN pg_namespace n ON n.oid = e.extnamespace
ORDER BY e.extname;

\getenv runtime_password LSK_RUNTIME_PASSWORD
\getenv ingest_password LSK_INGEST_PASSWORD
SELECT format('CREATE ROLE lsk_runtime LOGIN PASSWORD %L', :'runtime_password')
WHERE NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'lsk_runtime') \gexec
SELECT format('CREATE ROLE lsk_ingest LOGIN PASSWORD %L', :'ingest_password')
WHERE NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'lsk_ingest') \gexec

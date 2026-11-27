-- Executado pelo entrypoint do PostgreSQL na inicialização de um volume novo.
\getenv app_password ARBORIZA_APP_DB_PASSWORD
CREATE ROLE arboriza_app LOGIN PASSWORD :'app_password';
GRANT CONNECT ON DATABASE arboriza TO arboriza_app;
GRANT USAGE ON SCHEMA public TO arboriza_app;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO arboriza_app;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT USAGE, SELECT ON SEQUENCES TO arboriza_app;

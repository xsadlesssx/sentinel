#!/bin/sh
# Legt Rollen und Datenbanken an (ADR-0003). Läuft einmalig beim ersten Start der Datenbank.
#  - sentinel_app: Gruppenrolle ohne Login. Keine Owner-Rechte, kein BYPASSRLS.
#  - sentinel_app_login: Login-Rolle für die Anwendung, Mitglied von sentinel_app.
#  - keycloak_app: Login-Rolle für Keycloak, Besitzer der Datenbank keycloak.
set -eu

psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" <<EOSQL
CREATE ROLE sentinel_app NOLOGIN NOBYPASSRLS;
CREATE ROLE sentinel_app_login LOGIN NOBYPASSRLS PASSWORD '${SENTINEL_APP_DB_PASSWORD}' IN ROLE sentinel_app;
GRANT CONNECT ON DATABASE "$POSTGRES_DB" TO sentinel_app;
GRANT USAGE ON SCHEMA public TO sentinel_app;

CREATE ROLE keycloak_app LOGIN NOSUPERUSER NOBYPASSRLS PASSWORD '${SENTINEL_KEYCLOAK_DB_PASSWORD}';
CREATE DATABASE keycloak OWNER keycloak_app;
EOSQL

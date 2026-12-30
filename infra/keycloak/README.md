# Keycloak (OIDC-Anbieter)

Entscheidung: [ADR-0002](../../docs/adr/0002-keycloak-oidc.md).

## Inhalt

- `realm-sentinel.json`: Realm `sentinel` ohne Benutzer und ohne Secrets. Enthält die Rollen (`owner`, `admin`, `filialleiter`, `mitarbeiter`, `auditor`), den öffentlichen Client `sentinel-web` (PKCE S256) und den Audience-Mapper für `sentinel-api`.
- Die Passwort-Richtlinie verlangt mindestens 12 Zeichen. Die Anmeldung ist mit Brute-Force-Schutz abgesichert. Neue Benutzer müssen TOTP einrichten (Pflicht-Aktion `CONFIGURE_TOTP`).

## Benutzer anlegen (lokal)

Benutzer werden nicht in der Datei gespeichert, damit keine Zugangsdaten im Repo landen.

Der Audience-Mapper nutzt `included.custom.audience` (Wert `sentinel-api`). Die Option `included.client.audience` verlangt eine existierende Client-ID und setzt die Audience dann nicht. Ein Regressionstest (`backend/tests/test_keycloak_realm.py`) prüft das.

Der Realm-Import läuft nur beim ersten Start einer leeren Datenbank. Nach einer Änderung an der Datei muss die Dev-Datenbank zurückgesetzt werden, sonst bleibt der alte Stand.

1. Admin-Konsole öffnen: http://localhost:8080 (Admin-Zugang aus `infra/compose/.env`).
2. Realm `sentinel` wählen, Benutzer anlegen, Rolle zuweisen (z. B. `owner`).
3. Ein temporäres Passwort setzen. Beim ersten Login wird TOTP eingerichtet.

## Produktion

Die Entwicklungsvariante läuft mit `start-dev` und H2 oder Postgres ohne TLS. Für Produktion: `kc.sh build` und `start --optimized`, TLS-Terminierung, `KC_HOSTNAME`, getrennte Admin-Zugänge, Backups der Datenbank `keycloak`.

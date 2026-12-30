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

## Anmeldeereignisse für die Zentrale

Die Zentrale holt Anmeldungen und Fehlschläge über die Admin-API ab, mit dem Befehl
`uv run python -m app.jobs.cli anmeldungen-uebernehmen` im Verzeichnis `backend/`. Dafür braucht
es einen eigenen Client, den niemand für Anmeldungen nutzt:

1. Admin-Konsole, Realm `sentinel`, Clients, Create client. Client-ID `sentinel-audit`.
2. Client authentication einschalten. Service accounts roles einschalten. Standard flow und
   Direct access grants ausschalten.
3. Tab Service account roles: Client roles, Filter `realm-management`, Rolle `view-events`
   zuweisen.
4. Tab Credentials: das Client secret nur in die Umgebung der Zentrale eintragen, als
   `SENTINEL_KEYCLOAK_EVENTS_CLIENT_SECRET`. Nicht in die Datei und nicht ins Repo.
5. `SENTINEL_KEYCLOAK_EVENTS_CLIENT_ID` nur setzen, wenn der Client anders heißt.

Die Realm-Datei schaltet die Ereignisse `LOGIN` und `LOGIN_ERROR` ein und hält sie 30 Tage
(`eventsExpiration`). Keycloak speichert in seinen Ereignissen IP-Adressen. Die Zentrale
übernimmt sie nicht, Keycloak selbst behält sie aber so lange, wie die Frist reicht.

Bei einem bestehenden Realm stehen die Einstellungen nicht in der Datei, weil der Import nur in
eine leere Datenbank läuft. Dort unter Realm settings, Events, Save events einschalten und die
Frist (Expiration) auf 30 Tage setzen.


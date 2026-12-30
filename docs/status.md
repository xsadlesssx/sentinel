# Status

Stand: 2026-12-30

## Phase P0 (Fundament): in Arbeit

| Baustein | Stand |
|---|---|
| Repo, CLAUDE.md, ADR 0001 bis 0005, Threat-Model-Start | angelegt |
| Backend-Skelett: Konfiguration, Health, RFC-7807-Fehler, Request-ID | grün: ruff, mypy strict, 15 Tests |
| Mandanten-Schema mit RLS (Migration 0001) | SQL in PGlite geprüft: 17 Prüfungen grün (RLS, Fremdschreiben, Audit append-only, Downgrade). Nicht gegen echtes PostgreSQL. |
| Python-Integrationstests (`tests/integration/test_rls.py`) | grün gegen Compose-Postgres 16: 4 Tests (RLS, Fremdschreiben, Audit append-only). Migration 0001 eingespielt |
| Compose (Postgres, Keycloak, Valkey, SeaweedFS) und Initskript für Rollen | gestartet und geprüft mit Docker Desktop 4.103, WSL 2: Rollen korrekt, Valkey nur mit Passwort, Keycloak-Discovery, SeaweedFS mit signiertem Zugriff (Bucket, Objekt, Lesen, Löschen) |
| CI-Workflow (Lint, Typen, Tests, Lizenzen, Audit) | auf GitHub gestartet (Lauf 52817348899), stand zuletzt in der Warteschlange. Alle Schritte lokal grün |
| Keycloak: Realm-Export, Client, Rollen, TOTP-Pflicht, Compose | lokal live geprüft mit Keycloak 26.8.4 (Dev-Start ohne Docker, Java 21): Realm-Import, Discovery, JWKS, PKCE, TOTP-Einrichtung. Compose-Stack gestartet, Keycloak-Discovery aus dem Container erreichbar |
| Audience-Fehler im Realm-Export gefunden und behoben | `included.client.audience` setzte `sentinel-api` nicht; korrigiert auf `included.custom.audience`, Regressionstest in `tests/test_keycloak_realm.py` |
| Backend: Token-Prüfung (RS256, JWKS, Issuer, Audience), `GET /api/v1/me`, CORS, Realm-Regressionstest | grün: 33 Tests, 4 Integrationstests übersprungen |
| Infra-Lizenzen: Redis und MinIO ersetzt durch Valkey 9.2.2 (BSD-3) und SeaweedFS 4.59 (Apache-2.0) | erledigt. Policy-Test sperrt redis- und minio-Images. Alle vier Images geladen, Tags existieren, Container laufen |
| Frontend: Vite, React, TypeScript strict, Tailwind, OIDC-Login mit PKCE, Übersicht | grün: Typen, Lint, 32 Tests, Lizenzen, Build, Audit ohne Befund (Laufzeit) |
| Frontend-Login gegen echtes Keycloak (inkl. TOTP) | lokal grün: Login, TOTP-Einrichtung, Rückkehr, Backend antwortet 200 mit Kennung und Rolle. Nur lokal, nicht auf Test- oder Produktionsumgebung |
| Browser-Lauf im Frontend (manuell) | erledigt mit Testbenutzer `pruefer.test` (Rolle mitarbeiter), nur lokal. Zugangsdaten liegen außerhalb des Repos |
| Gitleaks, Semgrep, Trivy in CI | offen |
| Audit-Log: Auth-Ereignisse schreiben | offen |

## Nicht umgesetzt, bewusst

- Live-Alarm, Telefon-Benachrichtigung und Prüf-App (ADR-0004). Gehört zu P2 und P3.
- Personenbeschreibung im Alarm (Kleidung, Aussehen). Abgelehnt, siehe ADR-0004 und ADR-0005.

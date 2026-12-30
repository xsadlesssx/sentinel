# Status

Stand: 2026-12-30

## Phase P0 (Fundament): in Arbeit

| Baustein | Stand |
|---|---|
| Repo, CLAUDE.md, ADR 0001 bis 0005, Threat-Model-Start | angelegt |
| Backend-Skelett: Konfiguration, Health, RFC-7807-Fehler, Request-ID | grün: ruff, mypy strict, 15 Tests |
| Mandanten-Schema mit RLS (Migration 0001) | SQL in PGlite geprüft: 17 Prüfungen grün (RLS, Fremdschreiben, Audit append-only, Downgrade). Nicht gegen echtes PostgreSQL. |
| Python-Integrationstests (`tests/integration/test_rls.py`) | geschrieben, übersprungen: kein PostgreSQL lokal |
| Compose (Postgres, Keycloak, Valkey, SeaweedFS) und Initskript für Rollen | geschrieben und per YAML-Prüfung geprüft, nicht gestartet (kein Docker auf diesem Rechner) |
| CI-Workflow (Lint, Typen, Tests, Lizenzen, Audit) | geschrieben, nicht auf GitHub ausgeführt. Lokal geprüft: Lizenz-Option, pip-audit ohne Befund |
| Keycloak: Realm-Export, Client, Rollen, TOTP-Pflicht, Compose | lokal live geprüft mit Keycloak 26.8.4 (Dev-Start ohne Docker, Java 21): Realm-Import, Discovery, JWKS, PKCE, TOTP-Einrichtung. Compose selbst nicht gestartet (kein Docker) |
| Audience-Fehler im Realm-Export gefunden und behoben | `included.client.audience` setzte `sentinel-api` nicht; korrigiert auf `included.custom.audience`, Regressionstest in `tests/test_keycloak_realm.py` |
| Backend: Token-Prüfung (RS256, JWKS, Issuer, Audience), `GET /api/v1/me`, CORS, Realm-Regressionstest | grün: 33 Tests, 4 Integrationstests übersprungen |
| Infra-Lizenzen: Redis und MinIO ersetzt durch Valkey 9.2.2 (BSD-3) und SeaweedFS 4.59 (Apache-2.0) | erledigt. Policy-Test sperrt redis- und minio-Images. Image-Start ungeprüft (kein Docker) |
| Frontend: Vite, React, TypeScript strict, Tailwind, OIDC-Login mit PKCE, Übersicht | grün: Typen, Lint, 32 Tests, Lizenzen, Build, Audit ohne Befund (Laufzeit) |
| Frontend-Login gegen echtes Keycloak (inkl. TOTP) | lokal grün: Login, TOTP-Einrichtung, Rückkehr, Backend antwortet 200 mit Kennung und Rolle. Nur lokal, nicht auf Test- oder Produktionsumgebung |
| Browser-Lauf im Frontend (manuell) | erledigt mit Testbenutzer `pruefer.test` (Rolle mitarbeiter), nur lokal. Zugangsdaten liegen außerhalb des Repos |
| Gitleaks, Semgrep, Trivy in CI | offen |
| Audit-Log: Auth-Ereignisse schreiben | offen |

## Nicht umgesetzt, bewusst

- Live-Alarm, Telefon-Benachrichtigung und Prüf-App (ADR-0004). Gehört zu P2 und P3.
- Personenbeschreibung im Alarm (Kleidung, Aussehen). Abgelehnt, siehe ADR-0004 und ADR-0005.

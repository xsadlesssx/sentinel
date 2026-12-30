# Sentinel: Arbeitsanweisungen für Claude

## Produkt in einem Satz
Overlay-Analyse für bestehende IP-Kameras. Sie erkennt auffällige Handlungen im Zusammenhang mit Diebstahl und meldet sie als **Hinweis** an Mitarbeitende. **Ein Mensch prüft und entscheidet.**

## Nicht verhandelbare Regeln
1. **Keine automatischen Entscheidungen über Personen.** Jeder Alarm endet bei einer menschlichen Bestätigung. Das System setzt nie Maßnahmen (keine Sperren, Anzeigen, Mitteilungen an Dritte).
2. **Keine biometrische Identifikation.** Keine Gesichtserkennung, keine Gesichts-Embeddings, keine Re-Identifikation über Kameras hinweg. ADR-0005. CI und Tests blockieren bekannte Pakete.
3. **Keine Personenmerkmale** in Hinweisen, Push-Nachrichten, Logs oder Berichten: keine Kleidung, kein Aussehen, kein Alter, kein Geschlecht, keine Herkunft. ADR-0004 und ADR-0005.
4. **Live-Video verlässt den Standort nicht.** Die Erkennung läuft lokal am Edge. Nur kurze, verschlüsselte Ereignis-Clips gehen an die Zentrale.
5. **Mandantentrennung.** Jede Mandanten-Tabelle hat `tenant_id`. Row-Level-Security ist aktiv und mit `FORCE` erzwungen. Die Laufzeit-Rolle ist nicht Owner und hat kein `BYPASSRLS`. Jede Transaktion setzt `app.tenant_id` mit `set_config(..., true)`. ADR-0003.
6. **Keine Videos, Secrets oder Kundendaten** im Repo oder in Logs. Testvideos nur synthetisch (z. B. `ffmpeg -f lavfi testsrc`).
7. **Lizenzen:** nur kommerziell nutzbare Lizenzen (MIT, BSD, Apache-2.0). Keine AGPL- oder GPL-Abhängigkeiten. Jede neue Abhängigkeit wird in `docs/licenses.md` eingetragen.
8. **Secrets** nur über Umgebungsvariablen. `.env` wird nie committet. Nur `.env.example` mit Platzhaltern.
9. **Sprache:** UI und Nutzertexte auf Deutsch (i18n-fähig). Im Produkt nie „Überführung“, „Täter“ oder „Dieb“. Stattdessen: „Hinweis auf auffälliges Verhalten, bitte prüfen“.

## Stack
- Backend: Python 3.12, FastAPI, SQLAlchemy 2 (async), Alembic, Pydantic v2, uv
- Frontend: React, TypeScript, Vite, Tailwind (P0, folgt)
- Edge: Python 3.12, FFmpeg als Subprozess, SQLite-Outbox (P1)
- Daten: PostgreSQL (RLS), Valkey (Redis-kompatibel, BSD-3), SeaweedFS (S3-kompatibel, Apache-2.0, SSE-S3). Redis und MinIO sind wegen Regel 7 ausgeschlossen
- Auth: Keycloak (OIDC, TOTP), ADR-0002

## Befehle
Im Verzeichnis `backend/`:
- `uv sync` installiert die Abhängigkeiten
- `uv run pytest` führt die Tests aus. Integrationstests mit Datenbank laufen nur, wenn `SENTINEL_TEST_DATABASE_URL` gesetzt ist.
- `uv run ruff check . && uv run ruff format --check .` für Lint
- `uv run mypy app` für Typen (strict)
- `uv run uvicorn app.main:app --reload` startet den Dev-Server

Infrastruktur im Verzeichnis `infra/compose/`:
- `cp .env.example .env` und Passwörter setzen, dann `docker compose up -d`

## Konventionen
- Conventional Commits (`feat:`, `fix:`, `docs:`, `test:`, `chore:`, `ci:`).
- Nur auf ausdrücklichen Auftrag committen oder pushen.
- Jede Architekturentscheidung bekommt einen ADR in `docs/adr/`, nummeriert und mit Status.
- Sicherheitsrelevante Pfade (Auth, Mandanten, Export, Clip-Zugriff) brauchen Tests.
- Fehlerantworten im Format RFC 7807 (Problem Details).
- Logs enthalten keine personenbezogenen Inhalte. Nur IDs und technische Metadaten.

## Phasen und Freigabe
P0 Fundament → P1 Edge, Kamera, Clips → P2 Erkennung mit Overlay → P3 Ereignisse und Alarme → P4 Wissensdatenbank und Training → P5 Export, Audit, Datenschutz-Center → P6 Härtung und Pilot.

Am Ende jeder Phase: Tests grün, kurzer Bericht, Demo-Anleitung, dann auf Freigabe warten.

Aktueller Stand: siehe `docs/status.md`.

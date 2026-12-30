# Sentinel

Overlay-Analyse für bestehende IP-Kameras. Erkennt auffällige Handlungen im Zusammenhang mit Diebstahl und meldet sie als **Hinweis**. Ein Mensch prüft und entscheidet. Keine Gesichtserkennung, keine automatische Identifizierung.

Arbeitsanweisungen für die Entwicklung stehen in [CLAUDE.md](CLAUDE.md). Architekturentscheidungen stehen in [docs/adr](docs/adr). Der aktuelle Stand steht in [docs/status.md](docs/status.md).

## Verzeichnisse

| Pfad | Inhalt |
|---|---|
| `backend/` | Zentrale: API, Mandanten, Audit (FastAPI, PostgreSQL) |
| `edge/` | Edge-Agent beim Kunden (P1) |
| `frontend/` | Admin-Zentrale und Prüf-App (P0: Anmeldung und Übersicht gebaut) |
| `ml/` | Modelle und Auswertung (P2) |
| `infra/` | Entwicklungsumgebung und spätere IaC |
| `docs/` | ADRs, Lizenzen, Threat Model, Compliance |

## Entwicklung starten

1. Infrastruktur: `cd infra/compose`, `.env` aus `.env.example` anlegen, Passwörter setzen, `docker compose up -d`.
2. Frontend: `cd frontend`, `.env.local` aus `.env.example` anlegen, `npm ci`, `npm run dev` (Port 5173).
3. Backend: `cd backend`, `.env` aus `.env.example` anlegen, `uv sync`, `uv run alembic upgrade head`, `uv run pytest`, `uv run uvicorn app.main:app --reload`.

Integrationstests brauchen `SENTINEL_TEST_DATABASE_URL` und `SENTINEL_TEST_OWNER_URL`. Ohne diese Variablen werden sie übersprungen.

## Hinweis für Betreiber

Betreiber sind für Rechtsgrundlage, Betriebsrat-Beteiligung, Beschilderung und Löschfristen verantwortlich. Die Software bietet dafür Vorlagen, ersetzt aber keine Rechtsberatung.

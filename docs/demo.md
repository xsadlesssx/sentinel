# Demo: Sentinel lokal durchspielen

Diese Anleitung läuft ohne echte Kamera und mit synthetischem Testeingang. Sie zeigt den Weg vom Edge-Gerät über die Zentrale bis zur Prüfung durch einen Menschen.

## Voraussetzungen

- Docker Desktop mit WSL 2
- `uv` und Node.js
- FFmpeg und ffprobe im PATH oder über `SENTINEL_FFMPEG_BIN`. Hinweis: die Entwicklungsversion enthält GPL-Teile. Ein Produkt braucht einen LGPL-Build (siehe `docs/licenses.md`).
- Secrets liegen in `infra/compose/.env` (git-ignoriert). Werte werden nicht in Befehle oder Logs kopiert.

## 1. Stack starten

```powershell
docker compose -f infra/compose/docker-compose.yml --env-file infra/compose/.env up -d
```

## 2. Datenbank migrieren

Die Migration braucht die Besitzer-Verbindung in `SENTINEL_MIGRATION_DATABASE_URL`.

```powershell
cd backend
uv run alembic upgrade head
```

## 3. Mandant und Benutzer anlegen

Ausführlich in [betrieb.md](betrieb.md). Kurz:

```powershell
cd backend
uv run python -m app.jobs.cli mandant-anlegen --name "Filiale Nord"
uv run python -m app.jobs.cli benutzer-zuordnen --tenant <MANDANTEN-UUID> --subject <KEYCLOAK-SUB> --rolle mitarbeiter
```

## 4. Kamera und Gerät anlegen

Die Ausgabe enthält den Gerätetoken genau einmal. Sie wird nicht gespeichert und gehört nicht ins Repo.

```powershell
cd backend
uv run python -m app.jobs.cli geraet-anlegen --tenant <MANDANTEN-UUID> --kamera "Eingang" --geraet "Edge Demo"
```

Die Zeilen `SENTINEL_EDGE_CAMERA_ID=` und `SENTINEL_EDGE_DEVICE_TOKEN=` in eine Datei außerhalb des Repos speichern.

## 5. Zentrale starten

```powershell
cd backend
$env:SENTINEL_DATABASE_URL = "<Laufzeit-Verbindung der Rolle sentinel_app_login>"
$env:SENTINEL_CLIP_KEY = "<Base64-Schlüssel, 32 Byte>"
$env:SENTINEL_S3_ENDPOINT_URL = "http://127.0.0.1:8333"
$env:SENTINEL_S3_ACCESS_KEY = "<aus infra/compose/.env>"
$env:SENTINEL_S3_SECRET_KEY = "<aus infra/compose/.env>"
uv run uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Der Bucket `sentinel-clips` muss existieren. Der Speicher wird sonst beim ersten Clip nicht beschrieben.

## 6. Edge-Agent mit synthetischem Testeingang

Das Testsignal ist ein weißer Block, der über einen schwarzen Hintergrund läuft. Die Zonen stehen in `edge/config/zones.example.json`.

```powershell
cd edge
$env:SENTINEL_EDGE_INPUT_URL = "synthetisch"
$env:SENTINEL_EDGE_CENTRAL_URL = "http://127.0.0.1:8000"
$env:SENTINEL_EDGE_ZONES_FILE = "config/zones.example.json"
$env:SENTINEL_EDGE_DATA_DIR = "<Pfad außerhalb des Repos>"
$env:SENTINEL_CLIP_KEY = "<gleicher Schlüssel wie Zentrale>"
uv run python -m sentinel_edge --sekunden 60
```

Bei jedem Lauf entstehen neue Ereignis-IDs. Der Testeingang erzeugt daher bei jedem Lauf dieselben Hinweise erneut.

Mit einer echten Kamera setzt man `SENTINEL_EDGE_INPUT_URL` auf die RTSP-Adresse (`rtsp://...`). Der Agent nutzt dann TCP. Der Stream wird nicht aufgezeichnet, nur der Puffer aus Segmenten.

## 7. Prüfen

Die Weboberfläche braucht `VITE_OIDC_AUTHORITY`, `VITE_OIDC_CLIENT_ID` und `VITE_API_BASE_URL` in `frontend/.env.local`.

```powershell
cd frontend
npm run dev
```

Anmelden und `/hinweise` öffnen. Ein Hinweis zeigt Zeit, Kamera, Zone und Dauer, dazu eine schematische Lage. Die Entscheidung trifft ein Mensch. Den Clip lädt man herunter und öffnet ihn in einem Player wie VLC. Im Browser spielt er nicht zuverlässig ab.

## Tests je Teil

Die Backend-Tests laufen in einer eigenen Datenbank `sentinel_test`. Das Skript setzt sie vor jedem Lauf neu auf. Es bricht ab, wenn der Name nicht auf `_test` endet.

```powershell
cd backend
uv run python scripts/test_db.py
uv run pytest
cd ..\edge
uv run pytest
uv run python scripts/check_licenses.py
cd ..\frontend
npm test
```

Backend-Integrationstests brauchen `SENTINEL_TEST_OWNER_URL` und `SENTINEL_TEST_DATABASE_URL`. Edge-Tests mit FFmpeg werden übersprungen, wenn kein FFmpeg gefunden wird.

## Prüfseite: Einordnung des Hinweistyps

Auf der Prüfseite eines Hinweises steht unter den Hinweisdaten die Einordnung des Typs: was der Hinweis ist, was er **nicht** bedeutet und worauf zu achten ist. Darunter stehen die Grundregeln. Der Text kommt aus dem Wissenskatalog (`backend/app/wissen/katalog.py`, Version 1).

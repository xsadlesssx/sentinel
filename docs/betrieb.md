# Betrieb: Einrichtung, Aufbewahrung, Schlüssel

## Einrichtung eines Mandanten

Die Befehle laufen mit der Besitzer-Verbindung aus `SENTINEL_MIGRATION_DATABASE_URL`. Die Laufzeit-Rolle darf durch RLS keinen Mandanten anlegen. Jede Änderung wird im Audit-Log festgehalten.

```powershell
cd backend
uv run python -m app.jobs.cli mandant-anlegen --name "Filiale Nord"
uv run python -m app.jobs.cli benutzer-zuordnen --tenant <MANDANTEN-UUID> --subject <KEYCLOAK-SUB> --rolle mitarbeiter
```

- `--subject` ist die pseudonyme OIDC-Subject-ID aus Keycloak. Name und E-Mail werden nicht gespeichert.
- Rollen: `owner`, `admin`, `filialleiter`, `mitarbeiter`, `auditor`.
- Ein Benutzer hat genau eine Zuordnung. Eine zweite wird abgelehnt (`app/tenancy.py`).

## Aufbewahrung im Zeitplan

`backend/scripts/aufbewahrung.ps1` löscht abgelaufene Hinweise und Clips aller Mandanten. Die Zugangsdaten stehen in einer Datei außerhalb des Repos, zum Beispiel `D:\Betrieb\sentinel-aufbewahrung.env`:

```
SENTINEL_DATABASE_URL=<Laufzeit-Verbindung der Rolle sentinel_app_login>
SENTINEL_S3_ENDPOINT_URL=<Speicher>
SENTINEL_S3_ACCESS_KEY=<Schlüssel>
SENTINEL_S3_SECRET_KEY=<Geheimnis>
SENTINEL_CLIP_KEY=<Base64, 32 Byte>
SENTINEL_FFMPEG_BIN=<optional: Pfad zu ffmpeg für die Vorschau im Browser>
```

Eintrag in die Windows-Aufgabenplanung (einmalig von Hand ausführen):

```powershell
schtasks /Create /TN "Sentinel Aufbewahrung" /SC DAILY /ST 03:00 /RL LIMITED /TR "powershell -NoProfile -ExecutionPolicy Bypass -File D:\Projekte\sentinel\backend\scripts\aufbewahrung.ps1 -EnvFile D:\Betrieb\sentinel-aufbewahrung.env"
```

Die Datei muss nur das Dienstkonto lesen können. Der Lauf endet mit Code 1, wenn ein Clip nicht gelöscht werden konnte. Dann meldet die Aufgabenplanung den Fehler.

Die Mandantenliste liest die Funktion `tenant_ids_for_retention()` (Migration 0003) mit der Laufzeit-Rolle. Die Besitzer-Verbindung braucht der Lauf nicht.

## Schlüssel und Geheimnisse

- `SENTINEL_CLIP_KEY` liegt nur in der Umgebung. Ohne den Schlüssel sind alle Clips unlesbar. Eine Sicherungskopie gehört in einen Tresor, nicht ins Repo. Rotation ist offen.
- Gerätetoken: Die Zentrale speichert nur den SHA-256-Hash. Der Klartext wird bei der Anlage einmal angezeigt.
- Testdatenbank `sentinel_test`: wird mit `backend/scripts/test_db.py` neu aufgesetzt und nie für Betriebsdaten benutzt.

## Bekannte Grenzen

- Kein TLS. Die Zentrale läuft heute nur lokal oder hinter einer geschützten Verbindung.
- Die Vorschau im Browser wandelt den Clip nur um (Stream-Kopie, kein Neucodieren) und speichert nichts. Sie ist ohne `SENTINEL_FFMPEG_BIN` aus; dann bleibt der Download. Jeder Abruf wird protokolliert.
- Die Lizenzentscheidung für MPL-2.0 (`certifi`, `pathspec`) ist offen, siehe `licenses.md`.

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

- Die Anmeldeabholung liest höchstens 5000 Ereignisse je Lauf. Gibt es im Zeitfenster mehr, bricht der Lauf mit einer Meldung ab. Dann hilft nur ein Setzen des Zeigers von Hand.

## Speicher abgleichen

```powershell
uv run python -m app.jobs.cli speicher-abgleich --schonfrist-stunden 24
```

Der Befehl listet die Clip-Objekte im Speicher und vergleicht sie mit den Hinweisen aller Mandanten. Er zeigt Anzahl und Befunde. Ohne `--entfernen` ändert er nichts.

- Verwaist: Objekt ohne Hinweis und älter als die Schonfrist. Mit `--entfernen` wird es gelöscht. Pro Mandant entsteht ein Eintrag `speicher.verwaist_entfernt` im Audit-Log.
- Frisch: Objekt ohne Hinweis, aber jünger als die Schonfrist. Es wird nicht angefasst, weil der Upload gerade laufen kann.
- Hinweise ohne Objekt: Der Schlüssel zeigt auf ein Objekt, das fehlt. Das ist ein Befund für den Betrieb und keine Löschung. Der Befehl endet dann mit Code 1.

Die Schonfrist muss mindestens eine Stunde betragen. Der Befehl braucht `SENTINEL_S3_*` und `SENTINEL_DATABASE_URL`.

## Kamera-Status

Die Seite „Kameras“ zeigt je Edge-Gerät den Zustand:

- **Verbunden**: Das Gerät hat sich zuletzt gemeldet und lief.
- **Störung gemeldet, bitte prüfen**: Das Gerät meldet, dass FFmpeg nicht läuft oder neu startet.
- **Keine Verbindung, bitte prüfen**: Seit mehr als 300 Sekunden kein Kontakt. Ursache kann das Netz, das Gerät oder der Strom sein. Ohne Verbindung kommen keine neuen Hinweise an.
- **Noch nie verbunden**: Das Gerät hat sich noch nie gemeldet. Typisch nach der Einrichtung.

Die Schwelle steht in `SENTINEL_EDGE_OFFLINE_AFTER_SECONDS` (Standard 300, mindestens 60). Ein widerrufenes Gerät erscheint nicht mehr in der Liste.

## Anmeldeereignisse übernehmen

Der Befehl holt die Anmeldungen und Fehlschläge aus Keycloak und schreibt sie ins Audit-Log jedes
Mandanten, zu dem der Benutzer gehört. Aufruf im Verzeichnis `backend/`:

    uv run python -m app.jobs.cli anmeldungen-uebernehmen

Er braucht drei Werte in der Umgebung der Zentrale: `SENTINEL_DATABASE_URL` (Laufzeit-Rolle),
`SENTINEL_OIDC_ISSUER` (der Realm, z. B. `http://localhost:8080/realms/sentinel`) und
`SENTINEL_KEYCLOAK_EVENTS_CLIENT_SECRET` aus der Einrichtung in `infra/keycloak/README.md`.
Die Client-ID steht standardmäßig auf `sentinel-audit`.

- Exit 0: alles übernommen. Die Ausgabe zeigt, wie viele Ereignisse gelesen, neu, eingetragen
  und schon erfasst waren, sowie wie viele ohne Mandat oder ohne Benutzer blieben.
- Exit 1: Keycloak war nicht erreichbar, hat das Dienstkonto abgelehnt oder hat eine unerwartete
  Antwort gegeben. Der Zeiger bleibt dann unverändert, der nächste Lauf holt den Rest nach.
- Exit 2: Die Einrichtung ist unvollständig.

Ein Lauf pro Tag reicht. Die Zugangsdaten gehören in eine Datei außerhalb des Repos, nicht in die
Aufgabe selbst. Ein Skript für den Zeitplan gibt es noch nicht (offener Punkt).

Die Zentrale speichert keine IP-Adressen und keine Sitzungs-IDs. Keycloak selbst behält seine
Ereignisse 30 Tage (`eventsExpiration` im Realm).


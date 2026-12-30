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

## Phasen P1 bis P6 (Stand 2026-12-30, zweite Runde)

Alle Angaben beziehen sich auf die genannten Läufe. Ein echter RTSP-Kamerastrom war nicht verfügbar. Der Edge-Lauf nutzte einen synthetischen Testeingang.

| Phase | Stand | Gemessen | Offen |
|---|---|---|---|
| P1 Edge: Aufnahme, Clip, Verschlüsselung, Versand | grün | Edge: ruff, mypy strict, 30 Tests (echter FFmpeg-Lauf). Live gegen lokale Zentrale: 5 Ereignisse gesendet, 0 wartend. Alle 5 Clips in SeaweedFS: Größe, SHA-256 und Entschlüsselung mit Zentralschlüssel geprüft. Leere und unlesbare Segmente werden übersprungen statt den Agenten zu beenden. Bricht FFmpeg ab, startet der Agent es mit 5 bis 60 s Wartezeit neu; die Zeitachse bleibt erhalten. | echte Kamera nicht getestet; der Neustart ist mit einem Fake-Prozess geprüft, nicht mit einem echten Abbruch. Dev-FFmpeg enthält GPL-Teile, Produkt braucht LGPL-Build. Schlüssel nur als Umgebungsvariable |
| P2 Erkennung (zonenbasierte Bewegung, ADR-0008) | grün (synthetisch) | Hintergrundmodell, Entprellung, Abklingzeit, Tageslimit, Overlay nur als Geometrie. Keine Personen-, Gesichts- oder Merkmalsfelder in der Nutzlast (Test) | Schwellenwerte nicht an echten Bildern kalibriert, Fehlalarme bei Licht und Schatten unbekannt |
| P3 Zentrale: Hinweise, menschliche Prüfung, Clip-Zugriff | grün | Backend: 79 Tests gegen eigene Testdatenbank `sentinel_test` (RLS, Mandantentrennung, Widerruf, Prüfsumme, Audit). Einrichtung per CLI (Mandant, Benutzer, eine Zuordnung je Benutzer). Frontend: 63 Tests, Build | Vorschau im Browser ist gebaut, aber mit einem echten Kamera-Clip nicht geprüft; im Produkt braucht sie einen LGPL-FFmpeg. Kein Durchklicken mit echtem Keycloak-Benutzer mit Hinweisrolle |
| P4 Trainings-Gate und Wissenskatalog | grün, Inhalt offen | Stichprobe nur bei menschlicher Entscheidung und aktiver Freigabe, ohne Clip, Kamera-ID und Zeitpunkt (Test). Wissenskatalog Version 1: Endpunkt für alle Mitglieder, Einordnung und Grundregeln auf der Prüfseite, Tests auf verbotene Begriffe | Inhalt fachlich und rechtlich prüfen lassen. Kein Modelltraining (bewusst, ADR-0008). Weitere Hinweistypen erst mit Erkennung |
| P5 Datenschutz-Center | grün | Einstellungen mit Audit, CSV-Export mit Formelschutz, Aufbewahrung je Mandant und für alle (`--alle`), Startskript für die Aufgabenplanung (Lauf mit Testdatenbank geprüft) | Zeitplan in der Aufgabenplanung noch nicht eingerichtet. Aufbewahrung des Audit-Logs ungeklärt |
| P6 Härtung und Pilot-Vorbereitung | teilweise | Sicherheits-Header, Rate-Limit je Gerät (pro Prozess), Größengrenzen, verweigerte Zugriffe im Audit, Bedrohungsmodell, Pilot-Checkliste, ADR-0009, `pip-audit --strict` ohne Befund (Backend). Edge-Lizenzprüfung ohne Download: 22 Pakete, 0 Fehler, 2 MPL-Warnungen | TLS, Gitleaks, Semgrep, Trivy, verteiltes Rate-Limit, Schlüsselverwaltung und Rotation, mTLS, Anmeldeereignisse aus Keycloak, serverseitige Verschlüsselung (SSE-S3) |

Befunde und Änderungen aus dieser Runde:

- Die Backend-Tests laufen jetzt in der eigenen Datenbank `sentinel_test`. Vorher lagen Testmandanten in der Entwicklungsdatenbank. Die CI nutzt dieselbe Trennung.
- `.gitignore` hatte `*.ts` (gedacht für MPEG-TS-Videos). Damit fehlten alle TypeScript-Quellen im Repo, auch im Stand auf `main`. Die Regel ist auf Video-Endungen und Medienordner eingeschränkt. Vor dem nächsten Commit prüfen, dass alle `.ts`-Dateien unter `frontend/src` erfasst sind.
- SSE-S3 scheitert an der SeaweedFS-Konfiguration (`InternalError` bei `PutObject`). Der Header wurde entfernt, ADR-0007 und Bedrohungsmodell sind angepasst.
- Edge-CI-Job ist ergänzt, aber nicht im GitHub-Lauf gesehen. Die YAML-Datei wurde mangels Parser nicht maschinell geprüft.
- Der Aufbewahrungslauf braucht keine Besitzer-Verbindung mehr. Die Mandantenliste liest die Funktion `tenant_ids_for_retention()` (Migration 0003).
- Die Edge-Lizenzprüfung meldet `certifi` und `pathspec` als MPL-2.0. Die Entscheidung liegt beim Projekt (siehe `licenses.md`).

## Nachtrag: Vorschau, Geheimnis-Scan, Edge-Neustart (Stand 2026-12-30)

- Vorschau im Browser: `GET /api/v1/hints/{id}/clip?format=mp4` wandelt den entschlüsselten Clip per FFmpeg in fragmentiertes MP4 um (`-c copy`), ohne Datei auf dem Datenträger. Der Abruf wird mit `format` im Audit festgehalten. Ohne `SENTINEL_FFMPEG_BIN` antwortet der Endpunkt mit 503. Die Oberfläche lädt die Vorschau erst auf Klick.
- Geheimnis-Scan `scripts/geheimnis_scan.py` (nur Standardbibliothek, läuft als CI-Job). Er gibt Ort, Art und einen Kurz-Hash aus, nie den Wert. Geprüfte Beispiel- und Testwerte stehen in `AUSNAHMEN` mit Hash; ändert sich der Wert, meldet der Scan ihn erneut. Die Werte wurden per Hash gegen die lokale Umgebung abgeglichen: keine Übereinstimmung.
- Edge-Neustart: Bricht FFmpeg ab, startet der Segmenter es neu. Wartezeit 5, 10, 20, 40, dann 60 Sekunden; nach 30 Sekunden stabilem Lauf wieder bei 5. Jeder Lauf schreibt eigene Dateien, damit Segmente, auf die Clips warten, nicht überschrieben werden.
- Abgleich des Objektspeichers: `speicher-abgleich` (CLI) listet die Objekte und vergleicht sie mit den Hinweisen. Verwaiste Objekte, die älter als die Schonfrist sind, werden nur mit `--entfernen` gelöscht, je Mandant im Audit-Log. Live gegen den lokalen SeaweedFS (nur lesend): 5 Objekte, alle mit Hinweis, 0 verwaist. 8 Hinweise der Entwicklungsdatenbank haben keinen Objektschlüssel im Speicher. Das sind Reste früherer Integrationstests.
- Tests: Backend 86 (7 neu für den Abgleich: 5 ohne Datenbank, 2 gegen die Testdatenbank).
- Kamera-Status: Das Edge-Gerät meldet alle 60 s, ob es läuft (`POST /api/v1/edge/heartbeat`, Zustand `laeuft` oder `stoerung`). Die Zentrale berechnet den Zustand beim Abruf (`GET /api/v1/kameras/status`): `verbunden`, `stoerung`, `keine_verbindung` (nach 300 s ohne Kontakt, einstellbar über `SENTINEL_EDGE_OFFLINE_AFTER_SECONDS`) oder `nie_verbunden`. Anzeige auf der Seite „Kameras“, für Mitarbeitende, Filialleitung und Admin. Auditor ist ausgeschlossen (Test).
- Tests: Edge 34, Backend 96 (10 neu für den Kamera-Status), Frontend 73 (10 neu). Die Frontend-Tests laufen auf diesem Rechner nur nacheinander (`--no-file-parallelism`). Parallel brach der Worker mit Speichermangel ab.
- Offen: Eine Meldung per E-Mail oder Telefon gibt es nicht, nur die Anzeige in der Oberfläche (ADR-0004 sieht das für später vor). Ein echter Kamera-Abbruch ist noch nicht geprüft.
- Anmeldeereignisse: `anmeldungen-uebernehmen` holt Anmeldungen und Fehlschläge (`LOGIN`, `LOGIN_ERROR`) über die Admin-API von Keycloak ab. Ein Dienstkonto mit der Rolle `view-events` liest sie. Jeder Eintrag landet im Audit-Log jedes Mandanten, zu dem der Benutzer gehört. Gespeichert werden Zeitpunkt, Fehlercode, Client und eine gekürzte Prüfsumme. IP-Adressen und Sitzungs-IDs landen nicht in der Zentrale. Dubletten verhindern die Prüfsumme und der Zeiger, gleichzeitige Läufe die Sperre.
- Tests: Backend ohne Datenbank 90 grün, 31 Integrationstests übersprungen. Der neue Integrationstest gegen PostgreSQL (Mandanten, Dubletten, Sperre) ist geschrieben, aber noch nicht gelaufen, weil Docker nicht lief.
- Offen: Die Abholung gegen einen echten Keycloak ist nicht geprüft. Die Ereignis-Einstellungen im Realm sind nur in der Datei, noch nicht importiert.

## Nicht umgesetzt, bewusst

- Live-Alarm, Telefon-Benachrichtigung und Prüf-App (ADR-0004). Gehört zu P2 und P3.
- Personenbeschreibung im Alarm (Kleidung, Aussehen). Abgelehnt, siehe ADR-0004 und ADR-0005.

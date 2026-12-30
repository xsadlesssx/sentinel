# Bedrohungsmodell (Stand P6)

Methode: STRIDE, auf die Sentinel-Komponenten bezogen. Jede Zeile nennt die Gegenmaßnahme und ihren Stand. Offene Punkte stehen unter „offen“.

## Werte

- Videoclips (verschlüsselt auf Edge und im Objektspeicher, entschlüsselt nur auf Abruf)
- Hinweise und menschliche Entscheidungen
- Audit-Log
- Geräte-Token und Clip-Schlüssel
- Mandantendaten (RLS)

## Akteure

- Edge-Gerät am Standort (teilweise vertrauenswürdig, kann kompromittiert sein)
- Mitarbeitende, Filialleitung, Admin, Auditor (Keycloak mit TOTP)
- Angreifer im Netz zwischen Edge und Zentrale
- Angreifer mit Zugriff auf Zentrale oder Speicher

## Bedrohungen

| Kategorie | Bedrohung | Gegenmaßnahme | Stand |
|---|---|---|---|
| Spoofing | Fremdes Gerät sendet Ereignisse | Geräte-Token, nur Hash in der Datenbank, Widerruf, Kamera-Bindung (ADR-0006) | umgesetzt, getestet |
| Spoofing | Gestohlene Nutzer-Tokens | RS256, Audience und Issuer geprüft, Rollen aus Token und Mitgliedschaft (ADR-0002) | umgesetzt, getestet |
| Spoofing | Netz-Mitschnitt des Geräte-Tokens | TLS in Produktion | offen (Zentrale läuft lokal über HTTP) |
| Tampering | Veränderter Clip | AES-GCM mit Ereignis-Bindung (AAD), Prüfsumme beim Upload | umgesetzt, getestet |
| Tampering | Vertauschter Clip zwischen Ereignissen | AAD mit Ereignis-ID, Kamera und Zeit | umgesetzt, getestet |
| Repudiation | Entscheidung ohne Nachweis | Audit-Log mit Akteur und Entscheidung, append-only per Trigger | umgesetzt, getestet |
| Repudiation | Zugriff auf Clip ohne Spur | `clip.accessed` vor dem Lesen | umgesetzt, getestet |
| Information disclosure | Mandantenübergreifender Zugriff | RLS mit FORCE, Laufzeit-Rolle ohne BYPASSRLS, nur zwei SECURITY-DEFINER-Funktionen | umgesetzt, getestet |
| Information disclosure | Personenmerkmale in Nutzlasten | `extra="forbid"` im Ingest, keine Felder für Personen (ADR-0004) | umgesetzt, getestet |
| Information disclosure | Clip-Klartext auf Platte | Clips sind auf Edge und im Speicher AES-256-GCM-verschlüsselt. SSE-S3 ist nicht aktiv (SeaweedFS-Fehler im Live-Test) | umgesetzt, Schlüssel als Umgebungsvariable |
| Information disclosure | Verwaiste Clips nach fehlgeschlagener Löschung | `speicher-abgleich` findet Objekte ohne Hinweis. Entfernen nur mit `--entfernen`, mit Schonfrist und Audit je Mandant | umgesetzt, getestet, live nur lesend geprüft |
| Information disclosure | Clip-Schlüssel als Einzelschlüssel pro Mandant | KMS mit Rotation | offen (P6-Folge) |
| Information disclosure | Fehlermeldungen mit Interna | RFC 7807 ohne Pfad und Eingabe, Logs ohne Personendaten | umgesetzt, getestet |
| Information disclosure | CSV-Formelinjektion im Export | Entschärfung von `=`, `+`, `-`, `@` | umgesetzt, getestet |
| Denial of service | Flut von Ereignissen oder Uploads | Rate-Limit je Gerät, Größengrenzen für Clips und Ereignisse | umgesetzt (pro Prozess). Verteilt über Valkey offen |
| Denial of service | Kamera fällt aus, niemand merkt es | Heartbeat alle 60 s, Zustand „keine Verbindung“ nach 300 s, Anzeige auf der Seite Kameras | umgesetzt, getestet. Meldung außerhalb der Anzeige offen |
| Repudiation | Anmeldeversuche sind nicht nachvollziehbar | Keycloak-Ereignisse je Mandant im Audit-Log, ohne IP und Sitzungs-ID, Dubletten über Prüfsumme | umgesetzt, Integrationstest gegen PostgreSQL offen |
| Denial of service | Riesiger JSON-Body | Obergrenzen für Overlay (50) und Clip-Größe | umgesetzt |
| Repudiation | Verweigerte Zugriffe ohne Spur | `zugriff.abgelehnt` im Audit-Log (Rolle, erforderliche Rollen), keine Personendaten | umgesetzt, getestet |
| Elevation | Mitarbeitende ändern Aufbewahrung oder Trainingsschalter | Nur Admin und Inhaber, Audit der Änderung | umgesetzt, getestet |
| Elevation | Auditor sieht Hinweise | Auditor hat keine Rechte auf Hinweise und Clips | umgesetzt, getestet |
| Elevation | Automatische Entscheidung | Kein Pfad ohne Mensch, DB-Prüfung: Status offen gleich keine Prüfer-ID | umgesetzt, getestet |
| Tampering im Browser | Clickjacking, MIME-Sniffing | X-Frame-Options DENY, nosniff, CSP `default-src 'none'` für API | umgesetzt, getestet |

## Offen vor dem Pilot

- TLS für alle Verbindungen (Edge zu Zentrale, Browser zu API, Keycloak)
- Benachrichtigung bei Kamera-Ausfall außerhalb der Anzeige (E-Mail, Telefon)
- Benutzer in mehreren Mandanten erscheinen mit jeder Anmeldung im Audit jedes Mandanten. Das ist nur ein Zeitpunkt, aber eine Sicht über Mandantengrenzen. Entscheidung offen.
- Keycloak speichert IP-Adressen in seinen Ereignissen. Die Frist von 30 Tagen begrenzt das, eine Verschlüsselung gibt es nicht.
- Eigener Keycloak-Admin-Zugang und Passwort-Rotation (ADR-0002)
- Anmeldeereignisse und Fehlschläge aus Keycloak in das Audit-Log übernehmen (verweigerte Zugriffe in der Zentrale sind umgesetzt)
- Gitleaks, Semgrep und Trivy in der CI (Werkzeuge brauchen Freigabe zum Herunterladen)
- Verteiltes Rate-Limit über Valkey
- Schlüsselverwaltung (KMS) und Rotation für Clips
- mTLS statt Geräte-Token (ADR-0006, eigener ADR nötig)
- Zeitplan für die Aufbewahrung praktisch einrichten (Skript, Anleitung und Mandantenliste mit Laufzeit-Rolle sind da)

# ADR-0006: Edge-Anbindung und Geräte-Token

- Status: akzeptiert (Umsetzung in P1 und P3)
- Datum: 2026-12-30

## Kontext

Der Edge-Agent steht beim Kunden und sendet Ereignisse und verschlüsselte Clips an die Zentrale. ADR-0004 nennt mTLS als Zielbild. mTLS braucht eine Zertifikatsausstellung (CA, Rotation, Widerruf), die noch nicht existiert. Trotzdem darf die Zentrale keine Ereignisse von unbekannten Geräten annehmen.

## Entscheidung

1. **Geräte-Token als Zwischenlösung.** Jedes Gerät bekommt bei der Anmeldung einen zufälligen Token (32 Byte, base64url). Die Zentrale speichert nur den SHA-256-Hash, nie den Klartext.
2. **Zuordnung zum Mandanten.** Der Token-Hash ist einem Mandanten und einem Gerät zugeordnet. Die Tabelle `edge_devices` hat RLS. Die Prüfung läuft über eine Funktion, die ohne Mandantenkontext nur den Hash-Treffer liefert.
3. **Ingest-Pfad.** Der Edge-Agent sendet:
   - `POST /api/v1/edge/events` mit Metadaten (JSON, Ereignis-ID, Kamera, Zone, Zeit, Hinweistyp, Overlay).
   - `PUT /api/v1/edge/events/{id}/clip` mit dem verschlüsselten Clip (octet-stream).
4. **Widerruf.** Ein Gerät lässt sich sperren (`revoked_at`). Gesperrte Token werden sofort abgelehnt.
5. **mTLS bleibt Ziel.** Es ersetzt den Token, sobald die CA steht. Das ist ein eigener ADR in P6.

## Konsequenzen

- Der Token ist ein Geheimnis am Gerät. Er gehört in die Umgebung des Agenten, nicht in Dateien im Repo.
- Ohne TLS im Transit ist der Token angreifbar. Die Zentrale läuft in der Entwicklung über HTTP. Produktion nur über TLS.
- Die Ingest-Pfade sind eigene Routen mit eigenen Tests (Sicherheitsrelevant laut CLAUDE.md).

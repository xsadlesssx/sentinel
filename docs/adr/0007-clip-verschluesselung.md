# ADR-0007: Clip-Verschlüsselung

- Status: akzeptiert, Schlüsselverwaltung als Zwischenlösung (Umsetzung in P1, P5)
- Datum: 2026-12-30

## Kontext

Ereignis-Clips verlassen den Standort. Sie müssen auf dem Transportweg und im Speicher geschützt sein (CLAUDE.md, Regel 4). Ein Zugriff auf einen Clip ist protokollpflichtig.

## Entscheidung

1. **Verfahren.** AES-256-GCM aus der Bibliothek `cryptography` (Apache-2.0 oder BSD). Pro Clip ein zufälliger 96-Bit-Nonce. Die Zeitstempel und die Ereignis-ID gehen als zusätzliche authentifizierte Daten (AAD) ein. Ein vertauschter Clip fällt beim Entschlüsseln auf.
2. **Format.** Ein Envelope: `SNTL` (4 Byte Magic), Version (1 Byte, aktuell 1), Nonce (12 Byte), dann Ciphertext mit 16 Byte Tag.
3. **Schlüssel (Zwischenlösung).** Ein 32-Byte-Schlüssel pro Mandant, base64-kodiert in der Umgebungsvariable `SENTINEL_CLIP_KEY` auf Edge und Zentrale. Der Schlüssel ist kein Repo-Inhalt.
4. **Speicher.** Die Zentrale legt nur den Ciphertext im Objektspeicher ab. Eine zusätzliche serverseitige Verschlüsselung (SSE-S3) ist nicht aktiv. Im Live-Test schlug `PutObject` mit dem Verschlüsselungs-Header in SeaweedFS mit `InternalError` fehl, ohne Header klappt der Upload. Der Schutz im Ruhezustand beruht deshalb allein auf der Clip-Verschlüsselung. SSE-S3 bleibt offen, bis die SeaweedFS-Konfiguration geprüft ist.
5. **Zugriff.** Die Zentrale entschlüsselt nur auf Anfrage eines berechtigten Menschen und streamt den Klartext über TLS. Jeder Zugriff schreibt einen Audit-Eintrag.

## Konsequenzen

- Ein Schlüssel pro Mandant ist eine Schwachstelle: Wer ihn hat, liest alle Clips. Ziel ist ein Schlüsselverwaltungsdienst (KMS) mit Rotation. Das ist offen für P6.
- Die Zentrale kann Clips entschlüsseln. Das ist nötig für die Prüfansicht. Der Klartext existiert nur im Speicher während der Anfrage.

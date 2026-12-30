# Checkliste vor dem Pilot

Diese Liste ist Voraussetzung für jeden Einsatz bei einem Kunden. Ohne Haken keine Inbetriebnahme.

## Technik

- [ ] TLS für Browser, API, Keycloak und Edge-Verbindung (mit gültigen Zertifikaten)
- [ ] Keycloak-Admin mit eigenem Passwort, TOTP für alle Konten, Brute-Force-Schutz aktiv
- [ ] SENTINEL_CLIP_KEY und S3-Zugangsdaten nur in der Laufzeitumgebung, Rotation festgelegt
- [ ] Geräte-Token je Kamera ausgestellt, Liste dokumentiert, Widerruf geprüft
- [ ] Backup der Datenbank und des Objektspeichers, Wiederherstellung getestet
- [ ] Aufbewahrungsfrist des Mandanten festgelegt, Lauf der Löschung eingeplant
- [ ] Lasttest mit realem Videostrom (Bitrate, Anzahl Kameras, Speicherbedarf)
- [ ] Gitleaks, Semgrep und Trivy in der CI grün
- [ ] Alle Abhängigkeiten geprüft (`pip-audit`, Lizenzregel), offene MPL-2.0-Pakete entschieden

## Recht und Betrieb

- [ ] Datenschutz-Folgenabschätzung (DSFA) abgeschlossen
- [ ] Betriebsrat informiert oder Vereinbarung getroffen, wo erforderlich
- [ ] Rechtsprüfung nach EU AI Act Art. 5 (verbotene Praktiken) dokumentiert
- [ ] Auftragsverarbeitung und Standort der Speicherung geklärt
- [ ] Schulung der Prüfenden: Ein Hinweis ist kein Befund, die Entscheidung trifft ein Mensch
- [ ] Verfahren für Auskunfts- und Löschanfragen
- [ ] Freigabe durch die verantwortliche Stelle schriftlich vorliegend

## Produkt

- [ ] Hinweistexte geprüft: keine Wörter wie „Überführung“, „Täter“ oder „Dieb“
- [ ] Keine Personenmerkmale in Hinweisen, Push-Nachrichten und Logs (Stichprobe)
- [ ] Telefon-Benachrichtigung (ADR-0004): Anbieter, Einwilligung und DSFA geklärt. Ohne diese Punkte bleibt es beim Log

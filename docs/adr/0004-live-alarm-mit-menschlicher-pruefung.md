# ADR-0004: Live-Alarm mit menschlicher Prüfung

- Status: akzeptiert (Umsetzung ab P2 und P3)
- Datum: 2026-12-30

## Kontext

Mitarbeitende sollen bei auffälligen Handlungen zeitnah informiert werden und die Szene direkt prüfen können. Gleichzeitig drohen Fehlalarme, Verwechslungen, unzulässige Personenbezüge und Eingriffe in Persönlichkeitsrechte. Die Spezifikation verlangt, dass die KI nur Hinweise liefert und ein Mensch entscheidet.

## Entscheidung

1. **Erkennung lokal.** Der Edge-Agent analysiert den Live-Stream im Gelände. Live-Video verlässt den Standort nicht.
2. **Ereignis-Clip.** Liegt ein Hinweis über der Schwelle und außerhalb des Cooldowns, erzeugt der Edge einen kurzen Clip (Standard: 10 s vor, 5 s nach dem Ereignis). Der Clip wird verschlüsselt an die Zentrale übertragen.
3. **Benachrichtigung ohne Inhalt.** Push oder Anruf an die diensthabende Person enthält nur: Filiale, Kamera und Zone, Uhrzeit, Hinweistyp, Ereignis-ID. Kein Bild, kein Video, keine Personenmerkmale.
4. **Prüfung in der Sentinel-App.** Die Person öffnet den Hinweis in der App. Voraussetzung: Anmeldung mit MFA und die Berechtigung „Ereignisse prüfen“. Jeder Clip-Abruf wird im Audit-Log festgehalten.
5. **Statusfluss:** `neu` → `in Prüfung` → `bestätigt` | `Fehlalarm` | `nicht beurteilbar`. Nur ein Mensch setzt einen Endstatus. Das System löst keine weiteren Schritte aus.
6. **Neutrale Sprache.** Die UI schreibt „Hinweis auf auffälliges Verhalten, bitte prüfen“. Die Begriffe „Überführung“, „Täter“ und „Dieb“ kommen im Produkt nicht vor.
7. **Nur technische Angaben im Hinweis.** Angezeigt werden Muster-Label (z. B. „Gegenstand in Tasche“), Konfidenz, Zone und Zeit. Kleidung und Aussehen werden nicht beschrieben.
8. **Begrenzung gegen Alarmflut.** Cooldown pro Kamera und Zone. Obergrenze an Hinweisen pro Kamera und Tag. Zeitplan für Betriebszeiten.
9. **Aufbewahrung.** Ereignis-Clips: Standard 30 Tage. Fehlalarm-Clips: nach 72 Stunden gelöscht, außer ein Admin gibt sie für das Training frei (P4).
10. **Keine Genauigkeitszusage.** Precision und Recall werden im Pilot gemessen und dokumentiert, bevor etwas versprochen wird.

## Abgelehnte Alternativen

- **Personenbeschreibung im Alarm oder Suche nach Kleidung und Aussehen über Kameras.** Das ermöglicht Verfolgung und Wiedererkennung einzelner Personen. Es erhöht das Risiko von Verwechslungen und Diskriminierung (AGG) und ist schwer rechtfertigbar. Abgelehnt.
- **Automatische Maßnahmen** (Sperren, Anzeigen, Hausverbote, Benachrichtigung Dritter). Verstößt gegen Prinzip 1. Abgelehnt.
- **Live-Stream in die Zentrale.** Widerspricht dem Grundprinzip und erfordert eine aufwendige DSFA. Abgelehnt.
- **Mitarbeitende bewerten.** Ausgeschlossen im Standard-Scope. Eine Einbeziehung braucht Betriebsrat-Mitbestimmung und eine Einstufung nach EU-KI-VO Anhang III Nr. 4. Offene Rechtsfrage.

## Konsequenzen

- Der Hinweis ist ein Verdacht mit Clip. Die Prüfung dauert Sekunden bis Minuten. Der Clip-Upload hängt vom Uplink des Standorts ab.
- Die Qualität ist erst nach Messung im Pilot belegbar.
- Offen, vor P3 zu klären: Rechtsprüfung der Verbotsnormen (Art. 5 EU-KI-VO), Betriebsrat, DSFA, Einwilligungs- und Hinweispflichten. Das ist keine Rechtsberatung.

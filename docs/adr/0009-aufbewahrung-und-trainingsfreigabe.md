# ADR-0009: Aufbewahrung, Löschung und Trainingsfreigabe

- Status: akzeptiert (Umsetzung in P4 und P5)
- Datum: 2026-12-30

## Kontext

Hinweise und Clips enthalten Videomaterial von Personen. Die Spezifikation verlangt kurze, konfigurierbare Fristen. Ein Trainingsdatensatz darf nur entstehen, wenn ein Mensch den Hinweis geprüft hat und der Mandant zugestimmt hat. Ein Modell wird in diesem Schritt nicht trainiert (ADR-0008).

## Entscheidung

1. **Frist je Mandant.** `tenants.retention_days` (Standard 30, 1 bis 365). Hinweise, deren Ereigniszeit älter ist, werden gelöscht, samt Clip im Objektspeicher. Die Löschung läuft über `python -m app.jobs.cli aufbewahrung --tenant <id>` und schreibt `retention.bereinigt` ins Audit-Log.
2. **Reihenfolge.** Zuerst Datenbankzeilen löschen und committen, danach die Objekte entfernen. Schlägt das Entfernen eines Objekts fehl, bleibt die Zeile gelöscht. Das wird im Log und im Ergebnis gezählt. Ein verwaister Objektschlüssel ist die bekannte Restgefahr. Ein späterer Abgleich ist offen.
3. **Trainingsfreigabe ist ein Schalter.** `tenants.training_allowed` (Standard aus). Nur Admin und Inhaber dürfen ihn ändern. Jede Änderung wird mit den alten und neuen Werten im Audit-Log festgehalten.
4. **Trainingsstichprobe ohne Personendaten.** Eine Stichprobe entsteht nur bei einer menschlichen Entscheidung und nur bei aktiver Freigabe. Sie enthält Zone, Geometrie, Dauer und Entscheidung. Kein Clip, keine Kamera-ID, kein Zeitpunkt. Die Tabelle hat keinen Fremdschlüssel auf Hinweise, damit die Stichprobe die Löschung des Hinweises überlebt.
5. **Audit-Export.** Nur für Auditor, Admin und Inhaber, nur lesend und mit Obergrenze (10 000 Zeilen). Werte, die mit `=`, `+`, `-`, `@` beginnen, werden entschärft (CSV-Formelinjektion). Der Export selbst wird protokolliert.

## Konsequenzen

- Der Mandant muss die Frist festlegen. Die Standardfrist von 30 Tagen gilt bis dahin, und die Löschung läuft nicht automatisch. Ein Zeitplan (Cron) ist offen.
- Das Audit-Log bleibt append-only und wird nicht nach Frist gelöscht. Es enthält nur IDs und technische Metadaten. Die Aufbewahrungsfrist für das Audit-Log ist noch festzulegen (Rechtsprüfung).
- Eine Trainingsfreigabe ist keine Rechtsgrundlage. Die DSFA und die Prüfung nach EU AI Act Art. 5 bleiben Voraussetzung vor einem Modelltraining.

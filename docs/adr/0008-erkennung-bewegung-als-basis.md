# ADR-0008: Erkennung in P2: Bewegungsanalyse als Basis

- Status: akzeptiert (Umsetzung in P2). Modellwahl offen.
- Datum: 2026-12-30

## Kontext

P2 verlangt eine Erkennung mit Overlay. Die Spezifikation nennt Verhalten im Zusammenhang mit Diebstahl. Ein Verhaltensmodell braucht Trainingsdaten, eine Lizenzprüfung (AGPL-Modelle sind ausgeschlossen, CLAUDE.md Regel 7) und Rechtsprüfung (DSFA, Betriebsrat). Keines davon liegt vor.

## Entscheidung

1. **Bewegung in Zonen als Basis.** Der Edge-Agent vergleicht Graustufen-Bilder in definierten Zonen und meldet anhaltende Bewegung. Er erkennt keine Personen und keine Handlungen.
2. **Neutrale Sprache.** Der Hinweistyp heißt `auffaellige_bewegung`. Die Anzeige sagt: „Hinweis auf auffällige Bewegung in der Zone, bitte prüfen.“ Keine Aussage über Schuld oder Absicht.
3. **Schutzregeln.** Entprellung über mehrere Messungen, Cooldown pro Zone, Tagesdeckel pro Kamera (ADR-0004).
4. **Overlay als Metadaten.** Die Bounding-Boxen liegen als JSON am Ereignis. Die Oberfläche zeichnet sie über das Video. Die Frames werden nicht neu kodiert.
5. **Modell später.** Ein Modell kommt nur mit eigenem ADR: Lizenz, Trainingsdaten, Rechtsprüfung.

## Konsequenzen

- Die Bewegungsanalyse löst die Spezifikation nicht vollständig. Sie zeigt Bewegung, keine Handlung. Der Pilot braucht eine Modellentscheidung.
- Das Ergebnis ist fehleranfällig (Licht, Wind, Schatten). Die Prüfung durch einen Menschen bleibt der Kern.

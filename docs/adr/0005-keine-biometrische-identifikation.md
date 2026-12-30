# ADR-0005: Keine biometrische Identifikation und keine Personenmerkmale

- Status: akzeptiert, verbindlich für alle Phasen
- Datum: 2026-12-30

## Kontext

Das Produkt erkennt Handlungsmuster, keine Personen. Jede Funktion, die eine Person wiedererkennt, verfolgt oder beschreibt, verändert das Risikoprofil grundlegend. Das betrifft DSGVO (Art. 9 bei biometrischen Daten), EU-KI-VO und AGG.

## Entscheidung

1. **Keine Gesichtserkennung** und keine Gesichts-Embeddings. Keine Speicherung biometrischer Merkmale.
2. **Keine Re-Identifikation** einer Person über mehrere Kameras oder Zeiträume. Keine Personen-IDs über Zeit. Der Pose-Tracker vergibt nur kurzlebige Track-IDs innerhalb eines Zeitfensters und einer Kamera. Sie werden nach Ende des Fensters verworfen.
3. **Keine Personenmerkmale** in Ausgaben. Erlaubt sind Körperhaltung und Bewegungsmuster als Skelettdaten. Verboten sind Kleidung, Farbe, Haarfarbe, Alter, Geschlecht und Herkunft als Attribute.
4. **Durchsetzung automatisiert.** Die CI schlägt fehl, wenn eine blockierte Bibliothek in `backend/pyproject.toml`, `edge/pyproject.toml` oder `ml/` auftaucht. Der Test `backend/tests/test_policy.py` prüft die Liste. Blockiert sind unter anderem `face_recognition`, `insightface`, `deepface` und `dlib`.
5. **Code-Review-Pflicht.** Jede Änderung an Modellen, Tracking oder Ausgabe-Schemata braucht ein Review gegen diesen ADR.

## Konsequenzen

- Suche nach Personenmerkmalen ist nicht möglich. Das ist bewusst. Die Szene im Clip zeigt die Person, und der Mensch entscheidet anhand des Videos.
- Ein späteres Feature, das diese Regeln berührt, braucht einen neuen ADR, eine DSFA-Aktualisierung und eine Freigabe durch den Verantwortlichen.

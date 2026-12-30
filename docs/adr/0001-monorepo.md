# ADR-0001: Monorepo mit klaren Modulen

- Status: akzeptiert
- Datum: 2026-12-30

## Kontext

Das Produkt besteht aus Edge-Agent, Zentrale (Backend), Web-Frontend, ML-Pipeline, Infrastruktur und Dokumentation. Die Teile ändern sich gemeinsam, zum Beispiel Ereignis-Schemata zwischen Edge und Zentrale.

## Entscheidung

Ein Repository `sentinel` mit den Verzeichnissen `edge/`, `backend/`, `frontend/`, `ml/`, `infra/` und `docs/`. Es liegt außerhalb des Ordners `Tools-PCIOS`, damit CI, Secrets und Lizenzen getrennt bleiben.

## Konsequenzen

- Eine CI-Pipeline mit Pfadfiltern pro Modul.
- Gemeinsame Schemata liegen in `docs/api/` oder später in einem Paket `shared/`.

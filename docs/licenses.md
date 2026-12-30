# Lizenzen der Abhängigkeiten

Jede Abhängigkeit wird hier eingetragen. Erlaubt sind MIT, BSD, Apache-2.0 und ähnlich permissive Lizenzen. AGPL und GPL sind verboten (CLAUDE.md, Regel 7).

Die Tabelle wird nach dem Hinzufügen von Paketen mit `uv run pip-licenses --format=markdown` aktualisiert. Die CI prüft die verbotenen Lizenzen automatisch.

## Backend (Python)

Stand: 2026-12-30, geprüft mit `uv run pip-licenses` aus `backend/`.

Laufzeit-Abhängigkeiten (werden im Produkt ausgeliefert):

| Paket | Version | Lizenz |
|---|---|---|
| Mako | 1.4.3 | MIT |
| MarkupSafe | 3.0.4 | BSD-3-Clause |
| SQLAlchemy | 2.1.10 | MIT |
| alembic | 1.20.1 | MIT |
| annotated-doc | 0.0.7 | MIT |
| annotated-types | 0.9.0 | MIT |
| anyio | 4.17.0 | MIT |
| asyncpg | 0.32.0 | Apache-2.0 |
| click | 8.5.1 | BSD-3-Clause |
| fastapi | 0.170.7 | MIT |
| greenlet | 3.5.6 | MIT AND PSF-2.0 |
| h11 | 0.16.0 | MIT |
| idna | 3.22 | BSD-3-Clause |
| opentelemetry-api | 1.46.2 | Apache-2.0 |
| pydantic | 2.14.4 | MIT |
| pydantic-settings | 2.16.4 | MIT |
| pydantic_core | 2.50.5 | MIT |
| python-dotenv | 1.2.5 | BSD-3-Clause |
| starlette | 1.11.2 | BSD-3-Clause |
| structlog | 26.1.0 | MIT OR Apache-2.0 |
| typing-inspection | 0.4.5 | MIT |
| typing_extensions | 4.16.0 | PSF-2.0 |
| uvicorn | 0.58.0 | BSD-3-Clause |

Entwicklungswerkzeuge (nicht im Produkt): pytest, httpx, ruff, mypy, pip-licenses, pip-audit. Darin kommen `certifi` und `pathspec` unter MPL-2.0 vor. MPL-2.0 ist dateibasiertes Copyleft. Es betrifft nur Änderungen an diesen Dateien und ist für Entwicklungswerkzeuge unkritisch. Es wird vor der Auslieferung neu geprüft.

Bekannte Warnung: Starlette meldet beim TestClient, dass `httpx` als Testclient-Basis veraltet ist (Hinweis auf `httpx2`). Das ist eine Warnung, kein Fehler. Sie wird mit dem nächsten Versions-Update geprüft.

## Infrastruktur (Container-Images, nicht im Produkt-Code)

Stand: 2026-12-30. Diese Images stehen in `infra/compose/docker-compose.yml`.

Geprüft gegen den Lizenztext im Quellrepo: Valkey 9.2.2 (`COPYING`, BSD-3-Clause) und SeaweedFS 4.59 (`LICENSE`, Apache-2.0). Die Angaben zu Keycloak, PostgreSQL, Redis und MinIO stammen aus meinem Kenntnisstand und sind nicht am Lizenztext geprüft. Die Images enthalten zusätzlich Systempakete des Basisimages. Deren Lizenzen sind hier nicht geprüft.

| Image | Version | Lizenz | Bewertung |
|---|---|---|---|
| keycloak | 26.8.4 | Apache-2.0 (Kenntnisstand) | erlaubt |
| postgres | 16 | PostgreSQL-Lizenz, permissiv (Kenntnisstand) | erlaubt |
| valkey/valkey | 9.2.2 | BSD-3-Clause (geprüft) | erlaubt. Ersetzt Redis |
| chrislusf/seaweedfs | 4.59 | Apache-2.0 (geprüft) | erlaubt. Ersetzt MinIO |
| redis | ab 7.4 | RSALv2 / SSPLv1 (Kenntnisstand) | **verboten** nach CLAUDE.md Regel 7. Nicht mehr in Compose |
| minio | alle | AGPL-3.0 (Kenntnisstand) | **verboten** nach CLAUDE.md Regel 7. Nicht mehr in Compose |

Der Policy-Test `backend/tests/test_policy.py` schlägt fehl, sobald ein `redis`- oder `minio`-Image in Compose steht.

Geprüft am 2026-12-30 mit Docker Desktop 4.103 (WSL 2): Alle vier Images sind geladen und laufen. Größen: postgres 16 668 MB, keycloak 26.8.4 751 MB, valkey 9.2.2 178 MB, seaweedfs 4.59 1,13 GB. Der S3-Test mit signierten Anfragen (Bucket anlegen, Objekt schreiben, lesen, löschen) war erfolgreich.

## Frontend (npm)

Stand: 2026-12-30. Geprüft mit `npm run licenses` (Laufzeit) und `node scripts/check-licenses.mjs --all` (alles installierte).

Laufzeit-Abhängigkeiten (werden im Produkt ausgeliefert):

| Paket | Version | Lizenz |
|---|---|---|
| react | 19.3.1 | MIT |
| react-dom | 19.3.1 | MIT |
| scheduler | 0.28.0 | MIT |
| oidc-client-ts | 3.5.0 | Apache-2.0 |
| jwt-decode | 4.0.0 | MIT |

Entwicklungswerkzeuge (nicht im Produkt): 233 Pakete insgesamt, davon 185 MIT, 19 Apache-2.0, 11 ISC, 7 BSD-2-Clause, 4 BlueOak-1.0.0, 3 BSD-3-Clause, 2 MPL-2.0, 1 CC-BY-4.0 (Datenpaket, z. B. für Browserziele), 1 0BSD. MPL-2.0 ist dateibasiertes Copyleft und betrifft nur Entwicklungswerkzeuge. Keine GPL, AGPL, LGPL, SSPL oder BUSL.

Der Lizenzcheck läuft in der CI (`npm run licenses`) und schlägt bei jeder verbotenen oder unbekannten Lizenz fehl.

## Modelle (ML)

Noch nicht ausgewählt (P2). Jedes Modell und jede Gewichtsdatei braucht einen eigenen Eintrag mit kommerzieller Nutzbarkeit. Ultralytics-YOLO (AGPL-3.0) ist ausgeschlossen, sofern keine kommerzielle Lizenz vorliegt.
## Nachtrag P1 bis P6: Python

### Edge (`edge/`)

| Paket | Version | Lizenz | Verwendung |
|---|---|---|---|
| cryptography | 51.0.1 | Apache-2.0 OR BSD-3-Clause | AES-GCM für Clips (ADR-0007) |
| httpx | 0.29.0 | BSD-3-Clause | Upload an die Zentrale |
| httpcore, h11, anyio, idna, certifi | siehe Umgebung | BSD-3-Clause, MIT, MIT, BSD-3-Clause, MPL-2.0 | Abhängigkeiten von httpx |
| hatchling | aktuell | MIT | Build-Werkzeug |
| pathspec | 1.1.1 | MPL-2.0 | Abhängigkeit von hatchling (nur beim Bauen) |

Offen: `certifi` (MPL-2.0) ist zur Laufzeit im Edge-Agenten. Die Lizenz ist kommerziell nutzbar und hat eine dateibezogene Copyleft-Regel. CLAUDE.md nennt nur MIT, BSD und Apache-2.0, deshalb ist die Entscheidung des Projekts nötig (akzeptieren oder httpx durch die Standardbibliothek ersetzen).

### Backend (`backend/`)

| Paket | Lizenz | Verwendung |
|---|---|---|
| boto3, botocore, s3transfer | Apache-2.0 | S3-Client für SeaweedFS (ADR-0001) |
| cryptography | Apache-2.0 OR BSD-3-Clause | Entschlüsselung der Clips (ADR-0007) |
| jmespath | MIT | Abhängigkeit von botocore |
| python-dateutil | Apache-2.0 | Abhängigkeit von botocore |

Offen: `certifi` und `pathspec` sind auch im Backend als MPL-2.0 vorhanden (über Abhängigkeiten). Dieselbe Entscheidung wie im Edge-Agenten.

Die CI prüft Lizenzen mit `pip-licenses --fail-on` (AGPL, GPL). Die strengere Regel aus CLAUDE.md (nur MIT, BSD, Apache-2.0) wird dort nicht erzwungen. Eine Erweiterung der Prüfung ist offen.

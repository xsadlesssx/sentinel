# Threat Model (STRIDE), Stand P0

Dies ist der Startstand. Er wird in jeder Phase erweitert. Jede Zeile braucht am Ende eine Maßnahme und einen Test oder Prüfschritt.

| Komponente | Bedrohung (STRIDE) | Beispiel | Maßnahme | Status |
|---|---|---|---|---|
| Anmeldung | Spoofing | Passwort-Diebstahl, Phishing | OIDC über Keycloak, TOTP-MFA, Rate-Limit | geplant P0 |
| Token | Spoofing | gefälschtes JWT | Signaturprüfung, Issuer und Audience prüfen | geplant P0 |
| Mandantendaten | Information Disclosure | Mandant A liest Daten von B | RLS mit FORCE, Integrationstests | geplant P0 |
| Audit-Log | Tampering | nachträgliches Ändern von Einträgen | Trigger blockiert UPDATE, DELETE, TRUNCATE | geplant P0 |
| Audit-Log | Repudiation | Aktion wird geleugnet | Actor-ID, Zeit, Hash-Kette (P5) | teilweise |
| Kamera-Zugangsdaten | Information Disclosure | Klartext in DB oder Logs | AES-256-GCM, Schlüssel nur per Umgebung | geplant P1 |
| Edge-Zentrale-Verbindung | Spoofing, Tampering | gefälschter Edge-Agent | mTLS mit Gerätezertifikat | geplant P1 |
| Ereignis-Clips | Information Disclosure | Clip-Link wird weitergegeben | Presigned URL mit kurzer Laufzeit, Abruf wird auditiert | geplant P1 |
| Hinweis-Benachrichtigung | Information Disclosure | Bild im Push-Text | Push enthält nur Metadaten (ADR-0004) | geplant P3 |
| Hinweis-Benachrichtigung | Elevation of Privilege | Dritte erhalten Zugriff | Berechtigung „Ereignisse prüfen“, MFA, Audit | geplant P3 |
| Konfiguration | Tampering | Secret im Repo | Gitleaks in CI, `.env` nie committet | geplant P0 |
| Abhängigkeiten | Tampering | verwundbares Paket | pip-audit und npm audit in CI | geplant P0 |
| Biometrie | Information Disclosure | Gesichts-Embedding entsteht | ADR-0005, Paketsperre in CI und `test_policy.py` | P0 |
| Logs | Information Disclosure | Personenmerkmale in Logs | nur IDs und technische Felder, Review | P0 |
| Frontend-Token | Information Disclosure | XSS liest den Access-Token aus sessionStorage | strikte CSP (P6), kurze Laufzeit (5 min), langfristig Backend-for-Frontend | Restrisiko offen |
| Frontend-Anmeldung | Spoofing | Code-Abfangen beim Redirect | PKCE S256 erzwungen, Redirect-URIs fest konfiguriert | P0 gebaut |
| Token-Prüfung | Spoofing | alg=none oder HS256 mit öffentlichem Schlüssel | nur RS256, Tests in tests/test_auth.py | P0 gebaut |
| API (CORS) | Information Disclosure | fremde Website ruft die API mit Token auf | nur konfigurierte Herkünfte, keine Credentials | P0 gebaut |
| Keycloak-Admin | Elevation of Privilege | Admin-Konsole öffentlich erreichbar | Port nur auf 127.0.0.1 gebunden, Produktion mit eigenem Admin-Zugang und TLS | Dev gebunden, Prod offen |
| Brute-Force | Spoofing | Passwort-Raten | Brute-Force-Schutz im Realm, Passwort mind. 12 Zeichen, TOTP-Pflicht | P0 gebaut |

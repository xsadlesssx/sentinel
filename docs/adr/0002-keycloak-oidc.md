# ADR-0002: Authentifizierung über Keycloak (OIDC)

- Status: akzeptiert. Umsetzung in P0: Realm, Compose, Backend-Prüfung und Frontend-Login sind gebaut. Ein lokaler Live-Lauf mit Keycloak 26.8.4 ist erfolgreich (Login mit PKCE und TOTP, Backend nimmt den Token an). Der Compose-Stack läuft lokal mit Docker. Offen für Produktion: TLS, eigener Admin-Zugang.
- Datum: 2026-12-30

## Kontext

Wir brauchen Anmeldung, MFA (TOTP), Rollen und später SSO. Eigene Passwort-Verwaltung ist ein Risiko, das wir nicht selbst tragen wollen.

## Entscheidung

Keycloak (Apache-2.0) als OIDC-Provider. Das Backend prüft nur signierte Tokens (JWT) und liest Rollen und Mandanten-Zuordnung aus den Claims. MFA läuft über TOTP in Keycloak.

## Alternative

Eigene Auth mit argon2 und TOTP. Schneller gestartet, aber wir tragen selbst die Verantwortung für Sitzungen, Passwort-Reset und Brute-Force-Schutz.

## Konsequenzen

- Zusätzlicher Dienst im Compose-Setup, etwas mehr Speicherbedarf.
- Der Realm-Export liegt in `infra/keycloak/realm-sentinel.json` ohne Benutzer und ohne Secrets. Benutzer werden in der Admin-Konsole angelegt (siehe `infra/keycloak/README.md`).
- Keycloak läuft in `infra/compose/docker-compose.yml` mit Postgres als Datenbank. Version 26.8.4 ist fixiert.
- Das Backend prüft Tokens lokal gegen das JWKS des Realms (RS256, Issuer, Audience, Pflichtfelder). Es vertraut den Rollen aus `realm_access`, aber nur bekannten Rollen.
- Das Frontend nutzt Authorization Code mit PKCE (S256). Der Client `sentinel-web` ist öffentlich.
- Verifiziert lokal: Login-Durchlauf mit TOTP-Einrichtung gegen Keycloak 26.8.4 (Dev-Modus, Java 21, ohne Docker). Dabei war der Audience-Mapper falsch konfiguriert (`aud` nur `account`). Das ist korrigiert und per Test abgesichert.
- Der Compose-Start mit Docker ist lokal geprüft: Keycloak läuft aus dem Stack und liefert die Discovery-Daten.

# Sentinel Web (Frontend)

React, TypeScript, Vite, Tailwind. Anmeldung über Keycloak mit OIDC (Authorization Code mit PKCE). Der Client ist öffentlich und hat kein Geheimnis.

## Start

1. `cp .env.example .env.local` (Werte passen zur lokalen Keycloak- und Backend-Konfiguration).
2. `npm ci`
3. `npm run dev` startet den Dev-Server auf http://localhost:5173. Der Port ist fest, weil Keycloak nur diese Redirect-URI erlaubt.

## Prüfen

- `npm run typecheck`: TypeScript strict
- `npm run lint`: ESLint mit typescript-eslint und react-hooks
- `npm test`: Vitest mit jsdom
- `npm run licenses`: Lizenzprüfung der Laufzeit-Abhängigkeiten (Sperrliste: AGPL, GPL, LGPL, SSPL, BUSL)
- `npm audit --omit=dev`: Schwachstellen der Laufzeit-Abhängigkeiten
- `npm run build`: Produktions-Build

## Sicherheitsregeln für dieses Modul

- Tokens liegen nur in `sessionStorage` (ein Tab, keine Persistenz über Neustarts). Bekanntes Restrisiko: Ein XSS-Fehler könnte Tokens lesen. Gegenmaßnahmen: strikte CSP (folgt in P6) und langfristig ein Backend-for-Frontend, das Tokens nie an den Browser gibt.
- Der Code-Tausch läuft in `CallbackPage` genau einmal (Ref-Guard, auch unter StrictMode).
- Keine Personendaten in der URL, im Log oder in Fehlermeldungen. Die Oberfläche zeigt nur die pseudonyme Benutzerkennung.
- Texte stehen in `src/i18n/de.ts`. Verbotene Begriffe (CLAUDE.md, Regel 9) dürfen nicht vorkommen. Das prüft derzeit nur das Backend, nicht das Frontend.

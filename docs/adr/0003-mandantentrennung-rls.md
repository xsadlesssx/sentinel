# ADR-0003: Mandantentrennung über PostgreSQL Row-Level-Security

- Status: akzeptiert, Umsetzung in P0
- Datum: 2026-12-30

## Kontext

Jeder Kunde darf nur seine Daten sehen. Eine vergessene `WHERE tenant_id = ...`-Klausel im Anwendungscode darf nicht zu einem Datenleck führen.

## Entscheidung

1. Jede mandantenbezogene Tabelle hat `tenant_id uuid NOT NULL`.
2. `ENABLE ROW LEVEL SECURITY` und `FORCE ROW LEVEL SECURITY` sind gesetzt. Die Policy vergleicht `tenant_id` mit `current_setting('app.tenant_id', true)`. Ist der Wert nicht gesetzt, liefert die Abfrage keine Zeilen (fail closed).
3. Die Laufzeit-Rolle `sentinel_app` ist nicht Owner der Tabellen und hat kein `BYPASSRLS`. Die Migrationen laufen mit einer eigenen Owner-Rolle.
4. Jede Transaktion setzt den Mandanten mit `SELECT set_config('app.tenant_id', :id, true)`. Die dritte Angabe `true` gilt nur für die Transaktion.
5. Die Tabelle `tenants` hat eine eigene Policy. Das Anlegen neuer Mandanten läuft über eine separate Plattform-Funktion, nicht über die Laufzeit-Rolle.
6. Die Tabelle `audit_log` ist append-only. Ein Trigger verhindert UPDATE, DELETE und TRUNCATE, auch für die Owner-Rolle.
7. Integrationstests prüfen, dass Mandant A weder lesen noch schreiben kann, was Mandant B gehört.

## Konsequenzen

- Superuser umgehen RLS immer. Deshalb verbinden sich Anwendung und Tests nie als Superuser.
- Die Datenbank-Migrationen laufen als Owner. Die Anwendung hat nur die nötigen Rechte.
- Kein Query ohne gesetzten Mandanten. Das wird durch die Session-Schicht erzwungen (`app/db/tenant.py`).

"""Mandanten, Mitgliedschaften und Audit-Log mit Row-Level-Security (ADR-0003).

Die Migration läuft mit der Owner-Rolle (SENTINEL_MIGRATION_DATABASE_URL).
Die Laufzeit-Rolle sentinel_app wird im Initskript (infra/compose/initdb) angelegt,
damit Migrationen keine Rollen erzeugen müssen.
"""

from collections.abc import Sequence

from alembic import op

revision = "0001_tenants_rls"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# Jede Anweisung einzeln, damit Fehler eindeutig einer Zeile zugeordnet werden.
UPGRADE_STATEMENTS: list[str] = [
    # Mandanten. Die Laufzeit-Rolle darf nur den eigenen Mandanten lesen und ändern.
    """
    CREATE TABLE tenants (
        id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
        name text NOT NULL CHECK (length(name) BETWEEN 1 AND 200),
        camera_limit integer NOT NULL DEFAULT 4 CHECK (camera_limit >= 0),
        created_at timestamptz NOT NULL DEFAULT now()
    )
    """,
    # Globale Identitäten. Datenminimierung: nur die pseudonyme OIDC-Subject-ID,
    # keine E-Mail und kein Name. Angezeigt werden diese Daten aus dem IdP.
    """
    CREATE TABLE users (
        id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
        oidc_subject text NOT NULL UNIQUE CHECK (length(oidc_subject) BETWEEN 1 AND 255),
        created_at timestamptz NOT NULL DEFAULT now()
    )
    """,
    """
    CREATE TABLE memberships (
        tenant_id uuid NOT NULL REFERENCES tenants (id) ON DELETE CASCADE,
        user_id uuid NOT NULL REFERENCES users (id) ON DELETE CASCADE,
        role text NOT NULL CHECK (
            role IN ('owner', 'admin', 'filialleiter', 'mitarbeiter', 'auditor')
        ),
        created_at timestamptz NOT NULL DEFAULT now(),
        PRIMARY KEY (tenant_id, user_id)
    )
    """,
    # Audit-Log: wer hat wann was getan. Enthält keine Personendaten, nur IDs.
    """
    CREATE TABLE audit_log (
        id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
        tenant_id uuid NOT NULL REFERENCES tenants (id) ON DELETE RESTRICT,
        actor_user_id uuid,
        action text NOT NULL CHECK (length(action) BETWEEN 1 AND 100),
        target_type text,
        target_id text,
        occurred_at timestamptz NOT NULL DEFAULT now(),
        payload jsonb NOT NULL DEFAULT '{}'::jsonb
    )
    """,
    # Fail closed: ohne gesetzten Mandanten ist der Wert NULL und keine Zeile passt.
    """
    CREATE FUNCTION current_tenant_id() RETURNS uuid
        LANGUAGE sql STABLE
        AS $$ SELECT NULLIF(current_setting('app.tenant_id', true), '')::uuid $$
    """,
    "ALTER TABLE tenants ENABLE ROW LEVEL SECURITY",
    "ALTER TABLE tenants FORCE ROW LEVEL SECURITY",
    """
    CREATE POLICY tenant_self ON tenants
        USING (id = current_tenant_id())
        WITH CHECK (id = current_tenant_id())
    """,
    "ALTER TABLE memberships ENABLE ROW LEVEL SECURITY",
    "ALTER TABLE memberships FORCE ROW LEVEL SECURITY",
    """
    CREATE POLICY tenant_isolation ON memberships
        USING (tenant_id = current_tenant_id())
        WITH CHECK (tenant_id = current_tenant_id())
    """,
    "ALTER TABLE audit_log ENABLE ROW LEVEL SECURITY",
    "ALTER TABLE audit_log FORCE ROW LEVEL SECURITY",
    """
    CREATE POLICY tenant_isolation ON audit_log
        USING (tenant_id = current_tenant_id())
        WITH CHECK (tenant_id = current_tenant_id())
    """,
    # Append-only, auch für die Owner-Rolle: UPDATE, DELETE und TRUNCATE sind gesperrt.
    """
    CREATE FUNCTION audit_log_forbid_mutation() RETURNS trigger
        LANGUAGE plpgsql
        AS $$
        BEGIN
            RAISE EXCEPTION 'audit_log ist append-only';
        END;
        $$
    """,
    """
    CREATE TRIGGER audit_log_no_update_delete
        BEFORE UPDATE OR DELETE ON audit_log
        FOR EACH ROW EXECUTE FUNCTION audit_log_forbid_mutation()
    """,
    """
    CREATE TRIGGER audit_log_no_truncate
        BEFORE TRUNCATE ON audit_log
        FOR EACH STATEMENT EXECUTE FUNCTION audit_log_forbid_mutation()
    """,
    # Rechte der Laufzeit-Rolle. Mandanten werden nicht von der App angelegt (ADR-0003, Punkt 5).
    "GRANT SELECT, UPDATE ON tenants TO sentinel_app",
    "GRANT SELECT, INSERT, UPDATE, DELETE ON memberships TO sentinel_app",
    "GRANT SELECT, INSERT, UPDATE ON users TO sentinel_app",
    "GRANT SELECT, INSERT ON audit_log TO sentinel_app",
    "GRANT USAGE, SELECT ON SEQUENCE audit_log_id_seq TO sentinel_app",
]

DOWNGRADE_STATEMENTS: list[str] = [
    "DROP TABLE IF EXISTS audit_log",
    "DROP FUNCTION IF EXISTS audit_log_forbid_mutation()",
    "DROP TABLE IF EXISTS memberships",
    "DROP TABLE IF EXISTS users",
    "DROP TABLE IF EXISTS tenants",
    "DROP FUNCTION IF EXISTS current_tenant_id()",
]


def upgrade() -> None:
    for statement in UPGRADE_STATEMENTS:
        op.execute(statement)


def downgrade() -> None:
    for statement in DOWNGRADE_STATEMENTS:
        op.execute(statement)

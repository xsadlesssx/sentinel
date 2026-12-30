"""Kameras, Edge-Geräte, Hinweise, Trainingsstichproben und Aufbewahrung (P3 bis P5).

Alle Tabellen mit Mandantenbezug haben RLS mit FORCE (ADR-0003).

Zwei Funktionen mit SECURITY DEFINER sind die einzigen Wege über die Mandantengrenze:
- resolve_edge_device: findet ein Gerät über den Hash seines Tokens (ADR-0006).
- resolve_membership: findet die Mandanten eines Nutzers über seine OIDC-Subject-ID.
Beide liefern nur IDs und Rollen, keine Nutzdaten.
"""

from collections.abc import Sequence

from alembic import op

revision = "0002_edge_hinweise"
down_revision: str | None = "0001_tenants_rls"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

UPGRADE_STATEMENTS: list[str] = [
    # Einstellungen je Mandant. Standard: 30 Tage Aufbewahrung, keine Trainingsnutzung.
    "ALTER TABLE tenants ADD COLUMN retention_days integer NOT NULL DEFAULT 30 "
    "CHECK (retention_days BETWEEN 1 AND 365)",
    "ALTER TABLE tenants ADD COLUMN training_allowed boolean NOT NULL DEFAULT false",
    """
    CREATE TABLE cameras (
        id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
        tenant_id uuid NOT NULL REFERENCES tenants (id) ON DELETE CASCADE,
        name text NOT NULL CHECK (length(name) BETWEEN 1 AND 120),
        created_at timestamptz NOT NULL DEFAULT now()
    )
    """,
    # Geräte speichern nur den Hash des Tokens (ADR-0006). Widerruf über revoked_at.
    """
    CREATE TABLE edge_devices (
        id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
        tenant_id uuid NOT NULL REFERENCES tenants (id) ON DELETE CASCADE,
        camera_id uuid NOT NULL REFERENCES cameras (id) ON DELETE CASCADE,
        name text NOT NULL CHECK (length(name) BETWEEN 1 AND 120),
        token_hash text NOT NULL UNIQUE CHECK (length(token_hash) = 64),
        created_at timestamptz NOT NULL DEFAULT now(),
        revoked_at timestamptz,
        last_seen_at timestamptz
    )
    """,
    # Hinweise. Die ID kommt vom Edge, damit Wiederholungen idempotent sind.
    # Ein Hinweis ist offen oder von einem Menschen geprüft. Beides wird per CHECK erzwungen.
    """
    CREATE TABLE hints (
        id uuid PRIMARY KEY,
        tenant_id uuid NOT NULL REFERENCES tenants (id) ON DELETE CASCADE,
        camera_id uuid NOT NULL REFERENCES cameras (id) ON DELETE CASCADE,
        device_id uuid NOT NULL REFERENCES edge_devices (id) ON DELETE RESTRICT,
        zone_key text NOT NULL CHECK (length(zone_key) BETWEEN 1 AND 40),
        hint_type text NOT NULL CHECK (hint_type IN ('auffaellige_bewegung')),
        occurred_at timestamptz NOT NULL,
        duration_ms integer NOT NULL CHECK (duration_ms BETWEEN 0 AND 3600000),
        overlay jsonb NOT NULL DEFAULT '[]'::jsonb CHECK (jsonb_typeof(overlay) = 'array'),
        status text NOT NULL DEFAULT 'offen'
            CHECK (status IN ('offen', 'bestaetigt', 'verworfen')),
        reviewed_by uuid REFERENCES users (id),
        reviewed_at timestamptz,
        review_note text CHECK (review_note IS NULL OR length(review_note) <= 500),
        clip_key text,
        clip_sha256 text CHECK (clip_sha256 IS NULL OR length(clip_sha256) = 64),
        clip_bytes integer CHECK (clip_bytes IS NULL OR clip_bytes > 0),
        created_at timestamptz NOT NULL DEFAULT now(),
        CHECK ((status = 'offen') = (reviewed_by IS NULL)),
        CHECK ((status = 'offen') = (reviewed_at IS NULL))
    )
    """,
    "CREATE INDEX hints_tenant_status_time_idx ON hints (tenant_id, status, occurred_at DESC)",
    # Trainingsstichproben (P4). Nur Zone, Geometrie, Dauer und Entscheidung.
    # Kein Clip, kein Zeitpunkt und keine Kennung der Kamera. Kein Fremdschlüssel, damit die
    # Stichprobe die Löschung des Hinweises überlebt. Die Stichprobe enthält keine Personendaten.
    """
    CREATE TABLE training_samples (
        id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
        tenant_id uuid NOT NULL REFERENCES tenants (id) ON DELETE CASCADE,
        hint_id uuid NOT NULL UNIQUE,
        label text NOT NULL CHECK (label IN ('bestaetigt', 'verworfen')),
        zone_key text NOT NULL CHECK (length(zone_key) BETWEEN 1 AND 40),
        hint_type text NOT NULL CHECK (hint_type IN ('auffaellige_bewegung')),
        duration_ms integer NOT NULL CHECK (duration_ms BETWEEN 0 AND 3600000),
        overlay jsonb NOT NULL DEFAULT '[]'::jsonb CHECK (jsonb_typeof(overlay) = 'array'),
        created_at timestamptz NOT NULL DEFAULT now()
    )
    """,
    "ALTER TABLE cameras ENABLE ROW LEVEL SECURITY",
    "ALTER TABLE cameras FORCE ROW LEVEL SECURITY",
    "CREATE POLICY tenant_isolation ON cameras USING (tenant_id = current_tenant_id()) "
    "WITH CHECK (tenant_id = current_tenant_id())",
    "ALTER TABLE edge_devices ENABLE ROW LEVEL SECURITY",
    "ALTER TABLE edge_devices FORCE ROW LEVEL SECURITY",
    "CREATE POLICY tenant_isolation ON edge_devices USING (tenant_id = current_tenant_id()) "
    "WITH CHECK (tenant_id = current_tenant_id())",
    "ALTER TABLE hints ENABLE ROW LEVEL SECURITY",
    "ALTER TABLE hints FORCE ROW LEVEL SECURITY",
    "CREATE POLICY tenant_isolation ON hints USING (tenant_id = current_tenant_id()) "
    "WITH CHECK (tenant_id = current_tenant_id())",
    "ALTER TABLE training_samples ENABLE ROW LEVEL SECURITY",
    "ALTER TABLE training_samples FORCE ROW LEVEL SECURITY",
    "CREATE POLICY tenant_isolation ON training_samples USING (tenant_id = current_tenant_id()) "
    "WITH CHECK (tenant_id = current_tenant_id())",
    # Geräteanmeldung: der einzige mandantenübergreifende Lesepfad, nur über Token-Hash.
    """
    CREATE FUNCTION resolve_edge_device(p_token_hash text)
    RETURNS TABLE (tenant_id uuid, device_id uuid, camera_id uuid)
    LANGUAGE sql STABLE SECURITY DEFINER
    SET search_path = public, pg_temp
    SET row_security = off
    AS $$
        SELECT d.tenant_id, d.id, d.camera_id
        FROM edge_devices d
        WHERE d.token_hash = p_token_hash AND d.revoked_at IS NULL
    $$
    """,
    # Nutzeranmeldung: Mandanten eines Nutzers über die Subject-ID (ohne E-Mail).
    """
    CREATE FUNCTION resolve_membership(p_subject text)
    RETURNS TABLE (tenant_id uuid, user_id uuid, role text)
    LANGUAGE sql STABLE SECURITY DEFINER
    SET search_path = public, pg_temp
    SET row_security = off
    AS $$
        SELECT m.tenant_id, u.id, m.role
        FROM users u
        JOIN memberships m ON m.user_id = u.id
        WHERE u.oidc_subject = p_subject
    $$
    """,
    "REVOKE ALL ON FUNCTION resolve_edge_device(text) FROM PUBLIC",
    "REVOKE ALL ON FUNCTION resolve_membership(text) FROM PUBLIC",
    "GRANT EXECUTE ON FUNCTION resolve_edge_device(text) TO sentinel_app",
    "GRANT EXECUTE ON FUNCTION resolve_membership(text) TO sentinel_app",
    # Rechte der Laufzeit-Rolle. Löschen gilt nur für Aufbewahrung und ist über RLS begrenzt.
    "GRANT SELECT, INSERT, UPDATE ON cameras TO sentinel_app",
    "GRANT SELECT, INSERT, UPDATE ON edge_devices TO sentinel_app",
    "GRANT SELECT, INSERT, UPDATE, DELETE ON hints TO sentinel_app",
    "GRANT SELECT, INSERT, DELETE ON training_samples TO sentinel_app",
    "GRANT USAGE, SELECT ON SEQUENCE training_samples_id_seq TO sentinel_app",
    # Export für Auditoren: nur Lesen, RLS begrenzt auf den eigenen Mandanten.
    "GRANT SELECT ON audit_log TO sentinel_app",
]

DOWNGRADE_STATEMENTS: list[str] = [
    "DROP FUNCTION IF EXISTS resolve_membership(text)",
    "DROP FUNCTION IF EXISTS resolve_edge_device(text)",
    "DROP TABLE IF EXISTS training_samples",
    "DROP TABLE IF EXISTS hints",
    "DROP TABLE IF EXISTS edge_devices",
    "DROP TABLE IF EXISTS cameras",
    "ALTER TABLE tenants DROP COLUMN IF EXISTS training_allowed",
    "ALTER TABLE tenants DROP COLUMN IF EXISTS retention_days",
]


def upgrade() -> None:
    for statement in UPGRADE_STATEMENTS:
        op.execute(statement)


def downgrade() -> None:
    for statement in DOWNGRADE_STATEMENTS:
        op.execute(statement)

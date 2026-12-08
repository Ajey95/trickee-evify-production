"""Append private budget revisions and monotonically invalidate assignment-bound grants."""

from alembic import op
import sqlalchemy as sa

revision = "0021_financial_planning"
down_revision = "0020_supervisor_safety_hardening"
branch_labels = None
depends_on = None

FIELDS = {
    "users": ("driver_id", "role", "is_active", "deleted_at"),
    "finance_assets": (
        "operational_driver_id",
        "operational_vehicle_id",
        "enrollment_active",
        "driver_reference",
        "driver_verified",
        "partner_id",
    ),
}


def private_acl(kind, item):
    """New planner objects must remain private even under deployment-specific default ACLs."""
    db = op.get_bind()
    if kind == "FUNCTION":
        catalog = "pg_proc"
        acl, owner, reg = "proacl", "proowner", "to_regprocedure"
    else:
        catalog = "pg_class"
        acl, owner, reg = "relacl", "relowner", "to_regclass"
    grantees = db.scalars(
        sa.text(f"""SELECT DISTINCT r.rolname FROM {catalog} t,
        LATERAL aclexplode(t.{acl}) a JOIN pg_roles r ON r.oid=a.grantee
        WHERE t.oid={reg}(:item) AND a.grantee<>t.{owner}"""),
        {"item": item},
    ).all()
    op.execute(f"REVOKE ALL ON {kind} {item} FROM PUBLIC")
    for grantee in grantees:
        role = db.dialect.identifier_preparer.quote_identifier(grantee)
        op.execute(f"REVOKE ALL ON {kind} {item} FROM {role}")


def upgrade():
    pg = op.get_bind().dialect.name == "postgresql"
    epochs = "finance_planner_assignment_epochs"
    op.create_table(
        epochs,
        sa.Column("subject_kind", sa.String(20), primary_key=True),
        sa.Column("subject_id", sa.String(36), primary_key=True),
        sa.Column("epoch", sa.Integer(), nullable=False),
    )
    schema = (
        op.get_bind().dialect.identifier_preparer.quote(
            op.get_bind().exec_driver_sql("SELECT current_schema()").scalar_one()
        )
        if pg
        else None
    )
    for table, fields in FIELDS.items():
        increment = (
            f"INSERT INTO {epochs}(subject_kind,subject_id,epoch) VALUES ('{table}',NEW.id,1) "
            f"ON CONFLICT(subject_kind,subject_id) DO UPDATE SET epoch={epochs}.epoch+1"
        )
        if pg:
            increment = increment.replace(
                f"INSERT INTO {epochs}", f"INSERT INTO {schema}.{epochs}"
            )
            changed = " OR ".join(f"NEW.{c} IS DISTINCT FROM OLD.{c}" for c in fields)
            op.execute(f"""CREATE FUNCTION planning_epoch_{table}() RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER
                SET search_path=pg_catalog,pg_temp AS $$
                BEGIN IF {changed} THEN {increment}; END IF; RETURN NEW; END $$""")
            op.execute(f"REVOKE ALL ON FUNCTION planning_epoch_{table}() FROM PUBLIC")
            op.execute(
                f"CREATE TRIGGER planning_epoch_{table} AFTER UPDATE ON {table} FOR EACH ROW EXECUTE FUNCTION planning_epoch_{table}()"
            )
        else:
            changed = " OR ".join(f"NEW.{c} IS NOT OLD.{c}" for c in fields)
            op.execute(
                f"CREATE TRIGGER planning_epoch_{table} AFTER UPDATE OF {', '.join(fields)} ON {table} "
                f"WHEN {changed} BEGIN {increment}; END"
            )
    links = "finance_planner_ride_links"
    op.create_table(
        links,
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "job_id",
            sa.String(36),
            sa.ForeignKey("finance_earnings_outbox.id"),
            nullable=False,
        ),
        sa.Column("ride_id", sa.String(128)),
        sa.Column("known_at", sa.DateTime(), nullable=False),
    )
    op.create_index("ix_planner_ride_history", links, ["job_id", "known_at", "id"])
    op.create_index("ix_planner_ride_candidates", links, ["ride_id", "job_id"])
    clock = (
        "timezone('UTC',clock_timestamp())"
        if pg
        else "strftime('%Y-%m-%d %H:%M:%f','now')"
    )
    op.execute(
        f"INSERT INTO {links}(job_id,ride_id,known_at) SELECT id,ride_id,{clock} FROM finance_earnings_outbox"
    )
    if pg:
        op.execute(f"""CREATE FUNCTION planning_capture_ride() RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER
            SET search_path=pg_catalog,pg_temp AS $$ BEGIN
            IF TG_OP='INSERT' OR NEW.ride_id IS DISTINCT FROM OLD.ride_id THEN
              INSERT INTO {schema}.{links}(job_id,ride_id,known_at) VALUES(NEW.id,NEW.ride_id,{clock});
            END IF; RETURN NEW; END $$""")
        op.execute("REVOKE ALL ON FUNCTION planning_capture_ride() FROM PUBLIC")
        op.execute(
            "CREATE TRIGGER planning_capture_ride AFTER INSERT OR UPDATE OF ride_id ON finance_earnings_outbox FOR EACH ROW EXECUTE FUNCTION planning_capture_ride()"
        )
        op.execute(f"ALTER TABLE {links} ENABLE ROW LEVEL SECURITY")
        op.execute(f"REVOKE ALL ON {links} FROM PUBLIC")
    else:
        for operation in ("INSERT", "UPDATE OF ride_id"):
            when = (
                " WHEN OLD.ride_id IS NOT NEW.ride_id"
                if operation.startswith("UPDATE")
                else ""
            )
            op.execute(
                f"CREATE TRIGGER planning_ride_{operation.split()[0].lower()} AFTER {operation} ON finance_earnings_outbox{when} BEGIN "
                f"INSERT INTO {links}(job_id,ride_id,known_at) VALUES(NEW.id,NEW.ride_id,{clock}); END"
            )
    name = "finance_planning_revisions"
    op.create_table(
        name,
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column(
            "partner_id",
            sa.String(36),
            sa.ForeignKey("finance_partners.id"),
            nullable=False,
        ),
        sa.Column("asset_id", sa.String(36), nullable=False),
        sa.Column("data_tag", sa.String(20), server_default="finance", nullable=False),
        sa.Column(
            "beneficiary_id", sa.String(36), sa.ForeignKey("users.id"), nullable=False
        ),
        sa.Column(
            "driver_id", sa.String(36), sa.ForeignKey("drivers.id"), nullable=False
        ),
        sa.Column("kind", sa.String(16), nullable=False),
        sa.Column("record_key", sa.String(96), nullable=False),
        sa.Column("effective_from", sa.Date(), nullable=False),
        sa.Column("asset_epoch", sa.Integer(), nullable=False),
        sa.Column("user_epoch", sa.Integer(), nullable=False),
        sa.Column("revision", sa.Integer(), nullable=False),
        sa.Column("action_id", sa.String(80), nullable=False),
        sa.Column("command_hash", sa.String(64), nullable=False),
        sa.Column("payload", sa.JSON(), nullable=False),
        sa.Column("cash_review_after", sa.Date()),
        sa.Column("handle", sa.String(64)),
        sa.ForeignKeyConstraint(
            ["partner_id", "asset_id"],
            ["finance_assets.partner_id", "finance_assets.id"],
        ),
        sa.CheckConstraint("data_tag='finance'"),
        sa.CheckConstraint("revision>0"),
        sa.UniqueConstraint("beneficiary_id", "action_id"),
        sa.UniqueConstraint(
            "asset_id", "beneficiary_id", "driver_id", "kind", "record_key", "revision"
        ),
    )
    op.create_index(
        "ix_planning_window",
        name,
        ["partner_id", "asset_id", "beneficiary_id", "kind", "effective_from"],
    )
    op.create_index("ix_planning_handle", name, ["partner_id", "handle"], unique=True)
    op.create_index(
        "ix_planning_job_window",
        "finance_earnings_outbox",
        ["partner_id", "asset_id", "completed_at"],
    )
    op.create_index(
        "ix_planning_job_ride",
        "finance_earnings_outbox",
        ["partner_id", "asset_id", "source", "ride_id"],
    )
    if pg:
        op.execute(f"ALTER TABLE {epochs} ENABLE ROW LEVEL SECURITY")
        op.execute(f"REVOKE ALL ON {epochs} FROM PUBLIC")
        op.execute(f"ALTER TABLE {name} ENABLE ROW LEVEL SECURITY")
        op.execute(f"REVOKE ALL ON {name} FROM PUBLIC")
        for relation in (name, epochs, links):
            private_acl("TABLE", relation)
        private_acl("SEQUENCE", "finance_planner_ride_links_id_seq")
        for function in (
            "planning_epoch_users()",
            "planning_epoch_finance_assets()",
            "planning_capture_ride()",
        ):
            private_acl("FUNCTION", function)


def downgrade():
    raise RuntimeError(
        "Downgrade refused: private financial revision and consent history must be retained"
    )

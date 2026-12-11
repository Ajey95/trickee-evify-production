"""Frozen private road schema; preserve financial history and durable watermarks."""

from alembic import op
import sqlalchemy as sa

revision = "0027_road_authority"
down_revision = "0026_programme_statement_clock"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "vehicles", sa.Column("routing_profile", sa.String(20), nullable=True)
    )
    op.create_table(
        "road_positions",
        sa.Column(
            "vehicle_id",
            sa.String(length=36),
            sa.ForeignKey("vehicles.id"),
            primary_key=True,
            nullable=False,
        ),
        sa.Column(
            "driver_id",
            sa.String(length=36),
            sa.ForeignKey("drivers.id"),
            primary_key=False,
            nullable=False,
        ),
        sa.Column(
            "fleet_id",
            sa.String(length=36),
            sa.ForeignKey("fleets.id"),
            primary_key=False,
            nullable=False,
        ),
        sa.Column("identity", sa.String(length=128), nullable=True),
        sa.Column("sequence", sa.BigInteger(), nullable=True),
        sa.Column("captured_at", sa.DateTime(), nullable=True),
        sa.Column("lat", sa.Float(), nullable=True),
        sa.Column("lng", sa.Float(), nullable=True),
        sa.Column("accuracy_m", sa.Float(), nullable=True),
        sa.Column("watermark_sequence", sa.BigInteger(), nullable=False),
        sa.Column("watermark_captured_at", sa.DateTime(), nullable=True),
        sa.Column("usable", sa.Boolean(), nullable=False),
        sa.Column("revision", sa.Integer(), primary_key=False, nullable=False),
    )
    op.create_table(
        "road_fix_claims",
        sa.Column(
            "vehicle_id",
            sa.String(length=36),
            sa.ForeignKey("vehicles.id"),
            primary_key=True,
            nullable=False,
        ),
        sa.Column("identity", sa.String(length=128), primary_key=True, nullable=False),
        sa.Column(
            "driver_id",
            sa.String(length=36),
            sa.ForeignKey("drivers.id"),
            primary_key=False,
            nullable=False,
        ),
        sa.Column(
            "fleet_id",
            sa.String(length=36),
            sa.ForeignKey("fleets.id"),
            primary_key=False,
            nullable=False,
        ),
    )
    op.create_table(
        "road_journeys",
        sa.Column("id", sa.String(length=36), primary_key=True, nullable=False),
        sa.Column(
            "actor_id",
            sa.String(length=36),
            sa.ForeignKey("users.id"),
            primary_key=False,
            nullable=False,
        ),
        sa.Column(
            "vehicle_id",
            sa.String(length=36),
            sa.ForeignKey("vehicles.id"),
            primary_key=False,
            nullable=False,
        ),
        sa.Column(
            "driver_id",
            sa.String(length=36),
            sa.ForeignKey("drivers.id"),
            primary_key=False,
            nullable=False,
        ),
        sa.Column(
            "fleet_id",
            sa.String(length=36),
            sa.ForeignKey("fleets.id"),
            primary_key=False,
            nullable=False,
        ),
        sa.Column("binding", sa.JSON(), primary_key=False, nullable=False),
        sa.Column(
            "binding_hash", sa.String(length=64), primary_key=False, nullable=False
        ),
        sa.Column("state", sa.String(length=20), primary_key=False, nullable=False),
        sa.Column("reason", sa.String(length=80), primary_key=False, nullable=True),
        sa.Column("created_at", sa.DateTime(), primary_key=False, nullable=False),
        sa.Column("expires_at", sa.DateTime(), primary_key=False, nullable=False),
        sa.Column(
            "lease_token", sa.String(length=36), primary_key=False, nullable=True
        ),
        sa.Column("lease_until", sa.DateTime(), primary_key=False, nullable=True),
        sa.Column("attempts", sa.Integer(), primary_key=False, nullable=False),
        sa.Column("prepared_at", sa.DateTime(), primary_key=False, nullable=True),
        sa.Column("routes", sa.JSON(), primary_key=False, nullable=False),
        sa.Column("leg_lengths", sa.JSON(), primary_key=False, nullable=False),
        sa.Column("match_state", sa.JSON(), primary_key=False, nullable=False),
        sa.Column("distance", sa.JSON(), primary_key=False, nullable=True),
        sa.Column("leg", sa.Integer(), primary_key=False, nullable=False),
        sa.Column("revision", sa.Integer(), primary_key=False, nullable=False),
    )
    op.create_index(
        "ix_road_journeys_created_at", "road_journeys", ["created_at"], unique=False
    )
    op.create_index(
        "ix_road_journeys_fleet_id", "road_journeys", ["fleet_id"], unique=False
    )
    op.create_index("ix_road_journeys_state", "road_journeys", ["state"], unique=False)
    op.create_index(
        "ix_road_journeys_vehicle_id", "road_journeys", ["vehicle_id"], unique=False
    )
    op.create_table(
        "road_active",
        sa.Column(
            "actor_id",
            sa.String(length=36),
            sa.ForeignKey("users.id"),
            primary_key=True,
            nullable=False,
        ),
        sa.Column(
            "vehicle_id",
            sa.String(length=36),
            sa.ForeignKey("vehicles.id"),
            primary_key=True,
            nullable=False,
        ),
        sa.Column("context", sa.String(length=64), primary_key=True, nullable=False),
        sa.Column(
            "driver_id",
            sa.String(length=36),
            sa.ForeignKey("drivers.id"),
            primary_key=False,
            nullable=False,
        ),
        sa.Column(
            "fleet_id",
            sa.String(length=36),
            sa.ForeignKey("fleets.id"),
            primary_key=False,
            nullable=False,
        ),
        sa.Column(
            "generation", sa.String(length=36), primary_key=False, nullable=False
        ),
    )
    slots = op.create_table(
        "road_worker_slots",
        sa.Column("slot", sa.Integer(), primary_key=True, nullable=False),
        sa.Column("token", sa.String(length=36), primary_key=False, nullable=True),
        sa.Column("until", sa.DateTime(), primary_key=False, nullable=True),
        sa.Column("journey_id", sa.String(length=36), primary_key=False, nullable=True),
    )
    op.create_table(
        "road_tenants",
        sa.Column(
            "fleet_id",
            sa.String(length=36),
            sa.ForeignKey("fleets.id"),
            primary_key=True,
            nullable=False,
        ),
        sa.Column("served_at", sa.DateTime(), primary_key=False, nullable=False),
    )
    op.create_table(
        "road_epochs",
        sa.Column("kind", sa.String(length=30), primary_key=True, nullable=False),
        sa.Column("subject", sa.String(length=36), primary_key=True, nullable=False),
        sa.Column("revision", sa.Integer(), primary_key=False, nullable=False),
    )
    op.bulk_insert(slots, [{"slot": 1}, {"slot": 2}])
    op.create_index(
        "ix_vehicle_safety_fault_latest",
        "vehicle_safety_fault_events",
        ["vehicle_id", sa.text("latched_at DESC")],
    )
    op.create_index(
        "ix_road_driver_assignment_latest",
        "telemetry",
        ["driver_id", sa.text("recorded_at DESC"), sa.text("id DESC")],
    )
    op.create_index(
        "ix_road_vehicle_assignment_latest",
        "telemetry",
        ["vehicle_id", sa.text("recorded_at DESC"), sa.text("id DESC")],
    )
    if op.get_bind().dialect.name == "postgresql":
        from scripts.road_acl import install_core

        install_core(
            op.get_bind(),
            op.get_bind().exec_driver_sql("SELECT current_schema()").scalar(),
        )


def downgrade():
    raise RuntimeError(
        "Preserve durable GPS watermarks, journey generations and financial history; fix forward"
    )

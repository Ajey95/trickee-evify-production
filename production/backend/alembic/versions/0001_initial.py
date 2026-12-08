"""Initial core schema frozen from the original 0001 model definitions.

Replay later migrations for mobile, account access, supervisor, and finance.
"""
from alembic import op
import sqlalchemy as sa

revision = "0001_initial"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "fleets",
        sa.Column('id', sa.String(length=36), nullable=False),
        sa.Column('name', sa.String(length=255), nullable=False),
        sa.Column('city', sa.String(length=100), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_table(
        "drivers",
        sa.Column('id', sa.String(length=36), nullable=False),
        sa.Column('fleet_id', sa.String(length=36), nullable=False),
        sa.Column('driver_code', sa.String(length=50), nullable=False),
        sa.Column('full_name', sa.String(length=255), nullable=False),
        sa.Column('phone', sa.String(length=20), nullable=True),
        sa.Column('style_label', sa.String(length=50), nullable=False),
        sa.Column('personal_factor', sa.Float(), nullable=False),
        sa.Column('avg_regen_ratio', sa.Float(), nullable=False),
        sa.Column('avg_throttle_variance', sa.Float(), nullable=False),
        sa.Column('avg_current_30m', sa.Float(), nullable=False),
        sa.Column('avg_speed_30m', sa.Float(), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['fleet_id'], ['fleets.id']),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index(op.f('ix_drivers_driver_code'), 'drivers', ['driver_code'], unique=True)
    op.create_table(
        "vehicles",
        sa.Column('id', sa.String(length=36), nullable=False),
        sa.Column('fleet_id', sa.String(length=36), nullable=False),
        sa.Column('vehicle_code', sa.String(length=50), nullable=False),
        sa.Column('make', sa.String(length=100), nullable=False),
        sa.Column('model', sa.String(length=100), nullable=False),
        sa.Column('battery_capacity_kwh', sa.Float(), nullable=False),
        sa.Column('max_range_km', sa.Float(), nullable=False),
        sa.Column('battery_chemistry', sa.String(length=20), nullable=False),
        sa.Column('manufacture_year', sa.Integer(), nullable=False),
        sa.Column('is_active', sa.Boolean(), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['fleet_id'], ['fleets.id']),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index(op.f('ix_vehicles_vehicle_code'), 'vehicles', ['vehicle_code'], unique=True)
    op.create_table(
        "alerts",
        sa.Column('id', sa.String(length=36), nullable=False),
        sa.Column('vehicle_id', sa.String(length=36), nullable=False),
        sa.Column('driver_id', sa.String(length=36), nullable=True),
        sa.Column('alert_type', sa.String(length=50), nullable=False),
        sa.Column('message', sa.Text(), nullable=False),
        sa.Column('soc_at_alert', sa.Float(), nullable=True),
        sa.Column('nearest_charger', sa.String(length=255), nullable=True),
        sa.Column('charger_distance_m', sa.Integer(), nullable=True),
        sa.Column('is_resolved', sa.Boolean(), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['driver_id'], ['drivers.id']),
        sa.ForeignKeyConstraint(['vehicle_id'], ['vehicles.id']),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index(op.f('ix_alerts_created_at'), 'alerts', ['created_at'], unique=False)
    op.create_index(op.f('ix_alerts_vehicle_id'), 'alerts', ['vehicle_id'], unique=False)
    op.create_table(
        "predictions",
        sa.Column('id', sa.String(length=36), nullable=False),
        sa.Column('vehicle_id', sa.String(length=36), nullable=False),
        sa.Column('driver_id', sa.String(length=36), nullable=True),
        sa.Column('predicted_at', sa.DateTime(), nullable=False),
        sa.Column('actual_soc', sa.Float(), nullable=False),
        sa.Column('predicted_delta_soc', sa.Float(), nullable=False),
        sa.Column('predicted_next_soc', sa.Float(), nullable=False),
        sa.Column('true_next_soc', sa.Float(), nullable=True),
        sa.Column('ai_error', sa.Float(), nullable=True),
        sa.Column('dynamic_range_km', sa.Float(), nullable=False),
        sa.Column('predicted_range_km', sa.Float(), nullable=False),
        sa.Column('soh_factor', sa.Float(), nullable=False),
        sa.Column('thermal_factor', sa.Float(), nullable=False),
        sa.Column('aggression_factor', sa.Float(), nullable=False),
        sa.Column('window_size', sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(['driver_id'], ['drivers.id']),
        sa.ForeignKeyConstraint(['vehicle_id'], ['vehicles.id']),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index(op.f('ix_predictions_predicted_at'), 'predictions', ['predicted_at'], unique=False)
    op.create_index(op.f('ix_predictions_vehicle_id'), 'predictions', ['vehicle_id'], unique=False)
    op.create_table(
        "telemetry",
        sa.Column('id', sa.String(length=36), nullable=False),
        sa.Column('vehicle_id', sa.String(length=36), nullable=False),
        sa.Column('driver_id', sa.String(length=36), nullable=True),
        sa.Column('recorded_at', sa.DateTime(), nullable=False),
        sa.Column('soc', sa.Float(), nullable=False),
        sa.Column('current', sa.Float(), nullable=False),
        sa.Column('battery_voltage', sa.Float(), nullable=False),
        sa.Column('speed', sa.Float(), nullable=False),
        sa.Column('temp_max', sa.Float(), nullable=False),
        sa.Column('soh', sa.Float(), nullable=False),
        sa.Column('charge_plug', sa.Boolean(), nullable=False),
        sa.Column('ignition_on', sa.Boolean(), nullable=False),
        sa.Column('regen_status', sa.Boolean(), nullable=False),
        sa.Column('throttle_status', sa.Boolean(), nullable=False),
        sa.Column('cycle_count', sa.Integer(), nullable=False),
        sa.Column('cell_imbalance_mv', sa.Float(), nullable=False),
        sa.Column('wh_throughput', sa.Float(), nullable=False),
        sa.Column('lat', sa.Float(), nullable=True),
        sa.Column('lng', sa.Float(), nullable=True),
        sa.Column('power', sa.Float(), nullable=False),
        sa.Column('power_density', sa.Float(), nullable=False),
        sa.Column('temp_rise_rate', sa.Float(), nullable=False),
        sa.Column('voltage_sag_v', sa.Float(), nullable=False),
        sa.Column('r_internal_mohm', sa.Float(), nullable=False),
        sa.Column('minute_of_day', sa.Integer(), nullable=False),
        sa.Column('day_of_week', sa.Integer(), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['driver_id'], ['drivers.id']),
        sa.ForeignKeyConstraint(['vehicle_id'], ['vehicles.id']),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index(op.f('ix_telemetry_driver_id'), 'telemetry', ['driver_id'], unique=False)
    op.create_index(op.f('ix_telemetry_recorded_at'), 'telemetry', ['recorded_at'], unique=False)
    op.create_index(op.f('ix_telemetry_vehicle_id'), 'telemetry', ['vehicle_id'], unique=False)
    op.create_table(
        "trips",
        sa.Column('id', sa.String(length=36), nullable=False),
        sa.Column('vehicle_id', sa.String(length=36), nullable=False),
        sa.Column('driver_id', sa.String(length=36), nullable=False),
        sa.Column('started_at', sa.DateTime(), nullable=False),
        sa.Column('ended_at', sa.DateTime(), nullable=True),
        sa.Column('origin_lat', sa.Float(), nullable=True),
        sa.Column('origin_lng', sa.Float(), nullable=True),
        sa.Column('dest_lat', sa.Float(), nullable=True),
        sa.Column('dest_lng', sa.Float(), nullable=True),
        sa.Column('origin_label', sa.String(length=255), nullable=True),
        sa.Column('dest_label', sa.String(length=255), nullable=True),
        sa.Column('soc_start', sa.Float(), nullable=True),
        sa.Column('soc_end', sa.Float(), nullable=True),
        sa.Column('kwh_used', sa.Float(), nullable=True),
        sa.Column('distance_km', sa.Float(), nullable=True),
        sa.Column('route_taken', sa.String(length=50), nullable=True),
        sa.Column('recommended_route', sa.String(length=50), nullable=True),
        sa.Column('followed_nudge', sa.Boolean(), nullable=True),
        sa.ForeignKeyConstraint(['driver_id'], ['drivers.id']),
        sa.ForeignKeyConstraint(['vehicle_id'], ['vehicles.id']),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_table(
        "users",
        sa.Column('id', sa.String(length=36), nullable=False),
        sa.Column('email', sa.String(length=255), nullable=False),
        sa.Column('firebase_uid', sa.String(length=128), nullable=True),
        sa.Column('auth_provider', sa.String(length=50), nullable=False),
        sa.Column('password_hash', sa.String(length=255), nullable=False),
        sa.Column('full_name', sa.String(length=255), nullable=False),
        sa.Column('role', sa.String(length=50), nullable=False),
        sa.Column('fleet_id', sa.String(length=36), nullable=True),
        sa.Column('driver_id', sa.String(length=36), nullable=True),
        sa.Column('is_active', sa.Boolean(), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('updated_at', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['driver_id'], ['drivers.id']),
        sa.ForeignKeyConstraint(['fleet_id'], ['fleets.id']),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index(op.f('ix_users_email'), 'users', ['email'], unique=True)
    op.create_index(op.f('ix_users_firebase_uid'), 'users', ['firebase_uid'], unique=True)
    op.create_table(
        "wait_events",
        sa.Column('id', sa.String(length=36), nullable=False),
        sa.Column('vehicle_id', sa.String(length=36), nullable=False),
        sa.Column('driver_id', sa.String(length=36), nullable=True),
        sa.Column('started_at', sa.DateTime(), nullable=False),
        sa.Column('ended_at', sa.DateTime(), nullable=True),
        sa.Column('last_seen_at', sa.DateTime(), nullable=False),
        sa.Column('wait_type', sa.String(length=50), nullable=False),
        sa.Column('source', sa.String(length=50), nullable=False),
        sa.Column('ignition_on', sa.Boolean(), nullable=False),
        sa.Column('charge_plug', sa.Boolean(), nullable=False),
        sa.Column('lat', sa.Float(), nullable=True),
        sa.Column('lng', sa.Float(), nullable=True),
        sa.Column('duration_seconds', sa.Integer(), nullable=False),
        sa.Column('confidence', sa.Float(), nullable=False),
        sa.Column('restaurant_distance_m', sa.Integer(), nullable=True),
        sa.Column('charger_distance_m', sa.Integer(), nullable=True),
        sa.Column('context', sa.JSON(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['driver_id'], ['drivers.id']),
        sa.ForeignKeyConstraint(['vehicle_id'], ['vehicles.id']),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index(op.f('ix_wait_events_created_at'), 'wait_events', ['created_at'], unique=False)
    op.create_index(op.f('ix_wait_events_driver_id'), 'wait_events', ['driver_id'], unique=False)
    op.create_index(op.f('ix_wait_events_ended_at'), 'wait_events', ['ended_at'], unique=False)
    op.create_index(op.f('ix_wait_events_last_seen_at'), 'wait_events', ['last_seen_at'], unique=False)
    op.create_index(op.f('ix_wait_events_started_at'), 'wait_events', ['started_at'], unique=False)
    op.create_index(op.f('ix_wait_events_vehicle_id'), 'wait_events', ['vehicle_id'], unique=False)
    op.create_index(op.f('ix_wait_events_wait_type'), 'wait_events', ['wait_type'], unique=False)


def downgrade() -> None:
    op.drop_table("wait_events")
    op.drop_table("users")
    op.drop_table("trips")
    op.drop_table("telemetry")
    op.drop_table("predictions")
    op.drop_table("alerts")
    op.drop_table("vehicles")
    op.drop_table("drivers")
    op.drop_table("fleets")

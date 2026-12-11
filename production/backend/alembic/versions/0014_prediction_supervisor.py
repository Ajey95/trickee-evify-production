"""Explicit missing optional signals and prediction evidence."""
from alembic import op
import sqlalchemy as sa

revision = '0014_prediction_supervisor'
down_revision = '0013_mobile_action_button'
branch_labels = None
depends_on = None

OPTIONAL = {'charge_plug': sa.Boolean(), 'ignition_on': sa.Boolean(),
            'regen_status': sa.Boolean(), 'throttle_status': sa.Boolean(),
            'cycle_count': sa.Integer(), 'cell_imbalance_mv': sa.Float(),
            'wh_throughput': sa.Float(), 'temp_rise_rate': sa.Float(), 'r_internal_mohm': sa.Float()}


def upgrade():
    op.add_column("vehicles", sa.Column("safety_revision", sa.Integer(), nullable=False, server_default="0"))
    op.add_column("vehicles", sa.Column("safety_reviewed_at", sa.DateTime(), nullable=True))
    op.add_column("vehicles", sa.Column("safety_hold_reason", sa.String(80), nullable=True))
    op.add_column("vehicles", sa.Column("safety_hold_at", sa.DateTime(), nullable=True))
    with op.batch_alter_table('telemetry') as batch:
        batch.add_column(sa.Column('input_quality', sa.JSON(), nullable=True))
        for name, kind in OPTIONAL.items():
            batch.alter_column(name, existing_type=kind, nullable=True)
    op.add_column('predictions', sa.Column('input_quality', sa.JSON(), nullable=True))
    op.create_index('ix_prediction_vehicle_time', 'predictions', ['vehicle_id', 'predicted_at'])
    op.create_index('ix_mobile_vehicle_captured', 'mobile_location_points', ['vehicle_id', 'captured_at'])


def downgrade():
    # Refuse to fabricate values or silently delete incomplete evidence on rollback.
    connection = op.get_bind()
    if connection.execute(sa.text('SELECT COUNT(*) FROM vehicles WHERE safety_hold_reason IS NOT NULL')).scalar():
        raise RuntimeError('Rollback refused: active safety holds cannot be dropped')
    condition = ' OR '.join(f'{name} IS NULL' for name in OPTIONAL)
    if connection.execute(sa.text(f'SELECT COUNT(*) FROM telemetry WHERE {condition}')).scalar():
        raise RuntimeError('Rollback requires resolving nullable telemetry explicitly; no values were invented')
    op.drop_column("vehicles", "safety_revision")
    op.drop_column("vehicles", "safety_reviewed_at")
    op.drop_column("vehicles", "safety_hold_at")
    op.drop_column("vehicles", "safety_hold_reason")
    op.drop_index('ix_mobile_vehicle_captured', table_name='mobile_location_points')
    op.drop_index('ix_prediction_vehicle_time', table_name='predictions')
    op.drop_column('predictions', 'input_quality')
    with op.batch_alter_table('telemetry') as batch:
        batch.drop_column('input_quality')
        for name, kind in OPTIONAL.items():
            batch.alter_column(name, existing_type=kind, nullable=False)

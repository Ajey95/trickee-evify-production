"""Isolated email OTP state and shared attempt limits; no financial data changes."""
from alembic import op
import sqlalchemy as sa

revision = '0020_email_otp'
down_revision = '0019_finance_report_preferences'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table('auth_email_otp_challenges',
        sa.Column('user_id', sa.String(36), sa.ForeignKey('users.id'), primary_key=True),
        sa.Column('challenge_id', sa.String(64), nullable=False, unique=True),
        sa.Column('email_hash', sa.String(64), nullable=False),
        sa.Column('code_hash', sa.String(64), nullable=False),
        sa.Column('expires_at', sa.DateTime(), nullable=False),
        sa.Column('attempts', sa.Integer(), nullable=False),
        sa.Column('ready', sa.Boolean(), nullable=False),
        sa.Column('used_at', sa.DateTime(), nullable=True))
    op.create_table('auth_email_otp_limits',
        sa.Column('key', sa.String(96), primary_key=True),
        sa.Column('hits', sa.Integer(), nullable=False),
        sa.Column('resets_at', sa.DateTime(), nullable=False))
    op.create_index('ix_auth_email_otp_limits_resets_at', 'auth_email_otp_limits', ['resets_at'])


def downgrade():
    op.drop_index('ix_auth_email_otp_limits_resets_at', table_name='auth_email_otp_limits')
    op.drop_table('auth_email_otp_limits')
    op.drop_table('auth_email_otp_challenges')

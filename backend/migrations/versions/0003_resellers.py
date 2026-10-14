"""Revenda de um nível e vínculo permanente da reserva à carteira financiadora."""
from alembic import op
import sqlalchemy as sa
revision='0003_resellers'
down_revision='0002_reconciliation'
branch_labels=depends_on=None

def upgrade():
    op.create_table('resellers',
        sa.Column('tenant_id',sa.String(36),sa.ForeignKey('tenants.id'),primary_key=True),
        sa.Column('markup_bps',sa.Integer,nullable=False),
        sa.Column('enabled',sa.Integer,nullable=False),
        sa.CheckConstraint('markup_bps >= 0 AND markup_bps <= 50000',name='ck_reseller_markup'))
    op.create_table('subaccounts',
        sa.Column('tenant_id',sa.String(36),sa.ForeignKey('tenants.id'),primary_key=True),
        sa.Column('reseller_id',sa.String(36),sa.ForeignKey('resellers.tenant_id'),nullable=False),
        sa.Column('label',sa.String(80),nullable=False),
        sa.Column('created',sa.BigInteger,nullable=False))
    op.create_index('ix_subaccounts_reseller_id','subaccounts',['reseller_id'])
    op.create_table('request_funding',
        sa.Column('request_id',sa.String(36),sa.ForeignKey('inferences.id'),primary_key=True),
        sa.Column('wallet_id',sa.String(36),sa.ForeignKey('tenants.id'),nullable=False),
        sa.Column('wallet_reserved',sa.BigInteger,nullable=False),
        sa.CheckConstraint('wallet_reserved > 0',name='ck_funding_positive'))
    op.create_index('ix_request_funding_wallet_id','request_funding',['wallet_id'])

def downgrade():
    raise RuntimeError('Downgrade destrutivo indisponível. Preserve vínculos financeiros.')

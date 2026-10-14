"""Auditoria de conciliação; adição sem remover dados existentes."""
from alembic import op
import sqlalchemy as sa
revision = '0002_reconciliation'
down_revision = '0001_initial'
branch_labels = depends_on = None

def upgrade():
    op.create_table('reconciliations',
        sa.Column('id', sa.String(36), primary_key=True),
        sa.Column('request_id', sa.String(36), sa.ForeignKey('inferences.id'), nullable=False, unique=True),
        sa.Column('tenant_id', sa.String(36), sa.ForeignKey('tenants.id'), nullable=False),
        sa.Column('decision', sa.String(16), nullable=False),
        sa.Column('tokens_used', sa.BigInteger, nullable=False),
        sa.Column('refunded', sa.BigInteger, nullable=False),
        sa.Column('actor', sa.String(80), nullable=False),
        sa.Column('evidence_sha256', sa.String(64), nullable=False),
        sa.Column('created', sa.BigInteger, nullable=False),
        sa.CheckConstraint("decision IN ('refund', 'charge')", name='ck_reconciliation_decision'),
        sa.CheckConstraint('tokens_used >= 0', name='ck_reconciliation_tokens'),
        sa.CheckConstraint('refunded >= 0', name='ck_reconciliation_refund'))
    op.create_index('ix_reconciliations_tenant_id', 'reconciliations', ['tenant_id'])

def downgrade():
    raise RuntimeError('Downgrade destrutivo indisponível. Preserve a auditoria financeira.')

"""Esquema congelado da versão 0.1.0; não importa modelos mutáveis da aplicação."""
from alembic import op
import sqlalchemy as sa
revision = '0001_initial'
down_revision = None
branch_labels = depends_on = None

def legacy_metadata():
    m = sa.MetaData()
    sa.Table('tenants', m,
        sa.Column('id', sa.String(36), primary_key=True),
        sa.Column('balance', sa.BigInteger, nullable=False),
        sa.Column('token_balance', sa.BigInteger, nullable=False),
        sa.Column('suspended', sa.Integer, nullable=False),
        sa.Column('window', sa.BigInteger, nullable=False),
        sa.Column('count', sa.Integer, nullable=False),
        sa.CheckConstraint('balance >= 0'), sa.CheckConstraint('token_balance >= 0'))
    sa.Table('users', m,
        sa.Column('id', sa.String(36), primary_key=True),
        sa.Column('tenant_id', sa.String(36), sa.ForeignKey('tenants.id'), nullable=False, index=True),
        sa.Column('email', sa.String(254), nullable=False, unique=True),
        sa.Column('password', sa.String(512), nullable=False))
    sa.Table('credentials', m,
        sa.Column('id', sa.String(36), primary_key=True),
        sa.Column('tenant_id', sa.String(36), sa.ForeignKey('tenants.id'), nullable=False, index=True),
        sa.Column('digest', sa.String(64), nullable=False, unique=True),
        sa.Column('kind', sa.String(16), nullable=False),
        sa.Column('label', sa.String(80), nullable=False),
        sa.Column('expires', sa.BigInteger, nullable=False),
        sa.Column('revoked', sa.Integer, nullable=False))
    sa.Table('inferences', m,
        sa.Column('id', sa.String(36), primary_key=True),
        sa.Column('tenant_id', sa.String(36), sa.ForeignKey('tenants.id'), nullable=False, index=True),
        sa.Column('idem', sa.String(128), nullable=False),
        sa.Column('fingerprint', sa.String(64), nullable=False),
        sa.Column('status', sa.String(32), nullable=False),
        sa.Column('reserved', sa.BigInteger, nullable=False),
        sa.Column('tokens_reserved', sa.BigInteger, nullable=False),
        sa.Column('tokens_used', sa.BigInteger, nullable=False),
        sa.Column('latency_ms', sa.Integer, nullable=False),
        sa.Column('created', sa.BigInteger, nullable=False),
        sa.UniqueConstraint('tenant_id', 'idem'))
    sa.Table('ledger', m,
        sa.Column('id', sa.String(36), primary_key=True),
        sa.Column('tenant_id', sa.String(36), sa.ForeignKey('tenants.id'), nullable=False, index=True),
        sa.Column('amount', sa.BigInteger, nullable=False),
        sa.Column('reason', sa.String(128), nullable=False),
        sa.Column('created', sa.BigInteger, nullable=False))
    sa.Table('auth_windows', m,
        sa.Column('id', sa.String(64), primary_key=True),
        sa.Column('window', sa.BigInteger, nullable=False),
        sa.Column('count', sa.Integer, nullable=False))
    return m

def upgrade():
    for table in legacy_metadata().sorted_tables:
        op.execute(sa.schema.CreateTable(table))
        for index in table.indexes: op.execute(sa.schema.CreateIndex(index))

def downgrade():
    raise RuntimeError('Downgrade destrutivo indisponível. Use restauração previamente validada.')

import uuid
from sqlalchemy import create_engine, String, Integer, BigInteger, ForeignKey, UniqueConstraint, CheckConstraint, event
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker

def uid(): return str(uuid.uuid4())
class Base(DeclarativeBase): pass
class Tenant(Base):
    __tablename__ = 'tenants'
    __table_args__ = (CheckConstraint('balance >= 0'), CheckConstraint('token_balance >= 0'))
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    balance: Mapped[int] = mapped_column(BigInteger, default=0)
    token_balance: Mapped[int] = mapped_column(BigInteger, default=0)
    suspended: Mapped[int] = mapped_column(Integer, default=0)
    window: Mapped[int] = mapped_column(BigInteger, default=0)
    count: Mapped[int] = mapped_column(Integer, default=0)
class User(Base):
    __tablename__ = 'users'
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    tenant_id: Mapped[str] = mapped_column(ForeignKey('tenants.id'), index=True)
    email: Mapped[str] = mapped_column(String(254), unique=True)
    password: Mapped[str] = mapped_column(String(512))
class Credential(Base):
    __tablename__ = 'credentials'
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    tenant_id: Mapped[str] = mapped_column(ForeignKey('tenants.id'), index=True)
    digest: Mapped[str] = mapped_column(String(64), unique=True)
    kind: Mapped[str] = mapped_column(String(16))
    label: Mapped[str] = mapped_column(String(80), default='')
    expires: Mapped[int] = mapped_column(BigInteger, default=0)
    revoked: Mapped[int] = mapped_column(Integer, default=0)
class Inference(Base):
    __tablename__ = 'inferences'
    __table_args__ = (UniqueConstraint('tenant_id', 'idem'),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    tenant_id: Mapped[str] = mapped_column(ForeignKey('tenants.id'), index=True)
    idem: Mapped[str] = mapped_column(String(128))
    fingerprint: Mapped[str] = mapped_column(String(64))
    status: Mapped[str] = mapped_column(String(32), default='pending')
    reserved: Mapped[int] = mapped_column(BigInteger)
    tokens_reserved: Mapped[int] = mapped_column(BigInteger)
    tokens_used: Mapped[int] = mapped_column(BigInteger, default=0)
    latency_ms: Mapped[int] = mapped_column(Integer, default=0)
    created: Mapped[int] = mapped_column(BigInteger)
class Ledger(Base):
    __tablename__ = 'ledger'
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    tenant_id: Mapped[str] = mapped_column(ForeignKey('tenants.id'), index=True)
    amount: Mapped[int] = mapped_column(BigInteger)
    reason: Mapped[str] = mapped_column(String(128))
    created: Mapped[int] = mapped_column(BigInteger)

class AuthWindow(Base):
    __tablename__ = 'auth_windows'
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    window: Mapped[int] = mapped_column(BigInteger, default=0)
    count: Mapped[int] = mapped_column(Integer, default=0)

class Reconciliation(Base):
    __tablename__ = 'reconciliations'
    __table_args__ = (
        CheckConstraint("decision IN ('refund', 'charge')", name='ck_reconciliation_decision'),
        CheckConstraint('tokens_used >= 0', name='ck_reconciliation_tokens'),
        CheckConstraint('refunded >= 0', name='ck_reconciliation_refund'))
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    request_id: Mapped[str] = mapped_column(ForeignKey('inferences.id'), unique=True)
    tenant_id: Mapped[str] = mapped_column(ForeignKey('tenants.id'), index=True)
    decision: Mapped[str] = mapped_column(String(16))
    tokens_used: Mapped[int] = mapped_column(BigInteger)
    refunded: Mapped[int] = mapped_column(BigInteger)
    actor: Mapped[str] = mapped_column(String(80))
    evidence_sha256: Mapped[str] = mapped_column(String(64))
    created: Mapped[int] = mapped_column(BigInteger)

def database(url):
    args = {'check_same_thread': False, 'timeout': 30} if url.startswith('sqlite') else {}
    engine = create_engine(url, connect_args=args, pool_pre_ping=True)
    if url.startswith('sqlite'):
        @event.listens_for(engine, 'connect')
        def foreign_keys(connection, record):
            cursor=connection.cursor();cursor.execute('PRAGMA foreign_keys=ON');cursor.close()
    return engine, sessionmaker(engine, expire_on_commit=False)

class Reseller(Base):
    __tablename__ = 'resellers'
    __table_args__ = (CheckConstraint('markup_bps >= 0 AND markup_bps <= 50000', name='ck_reseller_markup'),)
    tenant_id: Mapped[str] = mapped_column(ForeignKey('tenants.id'), primary_key=True)
    markup_bps: Mapped[int] = mapped_column(Integer, default=0)
    enabled: Mapped[int] = mapped_column(Integer, default=1)

class Subaccount(Base):
    __tablename__ = 'subaccounts'
    tenant_id: Mapped[str] = mapped_column(ForeignKey('tenants.id'), primary_key=True)
    reseller_id: Mapped[str] = mapped_column(ForeignKey('resellers.tenant_id'), index=True)
    label: Mapped[str] = mapped_column(String(80))
    created: Mapped[int] = mapped_column(BigInteger)

class RequestFunding(Base):
    __tablename__ = 'request_funding'
    __table_args__ = (CheckConstraint('wallet_reserved > 0', name='ck_funding_positive'),)
    request_id: Mapped[str] = mapped_column(ForeignKey('inferences.id'), primary_key=True)
    wallet_id: Mapped[str] = mapped_column(ForeignKey('tenants.id'), index=True)
    wallet_reserved: Mapped[int] = mapped_column(BigInteger)

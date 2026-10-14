BEGIN;

CREATE TABLE alembic_version (
    version_num VARCHAR(32) NOT NULL,
    CONSTRAINT alembic_version_pkc PRIMARY KEY (version_num)
);

-- Running upgrade  -> 0001_initial

CREATE TABLE auth_windows (
    id VARCHAR(64) NOT NULL,
    "window" BIGINT NOT NULL,
    count INTEGER NOT NULL,
    PRIMARY KEY (id)
);

CREATE TABLE tenants (
    id VARCHAR(36) NOT NULL,
    balance BIGINT NOT NULL,
    token_balance BIGINT NOT NULL,
    suspended INTEGER NOT NULL,
    "window" BIGINT NOT NULL,
    count INTEGER NOT NULL,
    PRIMARY KEY (id),
    CHECK (balance >= 0),
    CHECK (token_balance >= 0)
);

CREATE TABLE credentials (
    id VARCHAR(36) NOT NULL,
    tenant_id VARCHAR(36) NOT NULL,
    digest VARCHAR(64) NOT NULL,
    kind VARCHAR(16) NOT NULL,
    label VARCHAR(80) NOT NULL,
    expires BIGINT NOT NULL,
    revoked INTEGER NOT NULL,
    PRIMARY KEY (id),
    FOREIGN KEY(tenant_id) REFERENCES tenants (id),
    UNIQUE (digest)
);

CREATE INDEX ix_credentials_tenant_id ON credentials (tenant_id);

CREATE TABLE inferences (
    id VARCHAR(36) NOT NULL,
    tenant_id VARCHAR(36) NOT NULL,
    idem VARCHAR(128) NOT NULL,
    fingerprint VARCHAR(64) NOT NULL,
    status VARCHAR(32) NOT NULL,
    reserved BIGINT NOT NULL,
    tokens_reserved BIGINT NOT NULL,
    tokens_used BIGINT NOT NULL,
    latency_ms INTEGER NOT NULL,
    created BIGINT NOT NULL,
    PRIMARY KEY (id),
    UNIQUE (tenant_id, idem),
    FOREIGN KEY(tenant_id) REFERENCES tenants (id)
);

CREATE INDEX ix_inferences_tenant_id ON inferences (tenant_id);

CREATE TABLE ledger (
    id VARCHAR(36) NOT NULL,
    tenant_id VARCHAR(36) NOT NULL,
    amount BIGINT NOT NULL,
    reason VARCHAR(128) NOT NULL,
    created BIGINT NOT NULL,
    PRIMARY KEY (id),
    FOREIGN KEY(tenant_id) REFERENCES tenants (id)
);

CREATE INDEX ix_ledger_tenant_id ON ledger (tenant_id);

CREATE TABLE users (
    id VARCHAR(36) NOT NULL,
    tenant_id VARCHAR(36) NOT NULL,
    email VARCHAR(254) NOT NULL,
    password VARCHAR(512) NOT NULL,
    PRIMARY KEY (id),
    FOREIGN KEY(tenant_id) REFERENCES tenants (id),
    UNIQUE (email)
);

CREATE INDEX ix_users_tenant_id ON users (tenant_id);

INSERT INTO alembic_version (version_num) VALUES ('0001_initial') RETURNING alembic_version.version_num;

-- Running upgrade 0001_initial -> 0002_reconciliation

CREATE TABLE reconciliations (
    id VARCHAR(36) NOT NULL,
    request_id VARCHAR(36) NOT NULL,
    tenant_id VARCHAR(36) NOT NULL,
    decision VARCHAR(16) NOT NULL,
    tokens_used BIGINT NOT NULL,
    refunded BIGINT NOT NULL,
    actor VARCHAR(80) NOT NULL,
    evidence_sha256 VARCHAR(64) NOT NULL,
    created BIGINT NOT NULL,
    PRIMARY KEY (id),
    CONSTRAINT ck_reconciliation_decision CHECK (decision IN ('refund', 'charge')),
    CONSTRAINT ck_reconciliation_tokens CHECK (tokens_used >= 0),
    CONSTRAINT ck_reconciliation_refund CHECK (refunded >= 0),
    UNIQUE (request_id),
    FOREIGN KEY(request_id) REFERENCES inferences (id),
    FOREIGN KEY(tenant_id) REFERENCES tenants (id)
);

CREATE INDEX ix_reconciliations_tenant_id ON reconciliations (tenant_id);

UPDATE alembic_version SET version_num='0002_reconciliation' WHERE alembic_version.version_num = '0001_initial';

-- Running upgrade 0002_reconciliation -> 0003_resellers

CREATE TABLE resellers (
    tenant_id VARCHAR(36) NOT NULL,
    markup_bps INTEGER NOT NULL,
    enabled INTEGER NOT NULL,
    PRIMARY KEY (tenant_id),
    CONSTRAINT ck_reseller_markup CHECK (markup_bps >= 0 AND markup_bps <= 50000),
    FOREIGN KEY(tenant_id) REFERENCES tenants (id)
);

CREATE TABLE subaccounts (
    tenant_id VARCHAR(36) NOT NULL,
    reseller_id VARCHAR(36) NOT NULL,
    label VARCHAR(80) NOT NULL,
    created BIGINT NOT NULL,
    PRIMARY KEY (tenant_id),
    FOREIGN KEY(tenant_id) REFERENCES tenants (id),
    FOREIGN KEY(reseller_id) REFERENCES resellers (tenant_id)
);

CREATE INDEX ix_subaccounts_reseller_id ON subaccounts (reseller_id);

CREATE TABLE request_funding (
    request_id VARCHAR(36) NOT NULL,
    wallet_id VARCHAR(36) NOT NULL,
    wallet_reserved BIGINT NOT NULL,
    PRIMARY KEY (request_id),
    CONSTRAINT ck_funding_positive CHECK (wallet_reserved > 0),
    FOREIGN KEY(request_id) REFERENCES inferences (id),
    FOREIGN KEY(wallet_id) REFERENCES tenants (id)
);

CREATE INDEX ix_request_funding_wallet_id ON request_funding (wallet_id);

UPDATE alembic_version SET version_num='0003_resellers' WHERE alembic_version.version_num = '0002_reconciliation';

COMMIT;



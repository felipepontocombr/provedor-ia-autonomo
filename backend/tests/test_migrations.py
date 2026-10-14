import pytest
from sqlalchemy import inspect, text, select
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from alembic.script import ScriptDirectory
from app.db import Base, database, Tenant
from app.migrate import upgrade, postgres_sql, config, HEAD

def legacy_schema(url):
    engine,Session=database(url)
    legacy=ScriptDirectory.from_config(config()).get_revision('0001_initial').module.legacy_metadata()
    legacy.create_all(engine)
    return engine,Session

def test_empty_upgrade_repeat_and_schema_matches_models(tmp_path):
    url=f'sqlite:///{tmp_path}/fresh.db'
    assert upgrade(url)==HEAD;assert upgrade(url)==HEAD
    engine,_=database(url)
    with engine.connect() as conn:
        assert conn.scalar(text('SELECT version_num FROM alembic_version'))==HEAD
        assert compare_metadata(MigrationContext.configure(conn),Base.metadata)==[]
    engine.dispose()

def test_adopt_legacy_preserves_balances(tmp_path):
    url=f'sqlite:///{tmp_path}/legacy.db';engine,Session=legacy_schema(url)
    with Session.begin() as db:db.add(Tenant(id='preserved',balance=123456,token_balance=654321))
    with pytest.raises(ValueError,match='não versionado'):upgrade(url)
    assert 'alembic_version' not in inspect(engine).get_table_names()
    upgrade(url,adopt_legacy=True)
    with Session() as db:
        t=db.get(Tenant,'preserved');assert (t.balance,t.token_balance)==(123456,654321)
    engine.dispose()

def test_adopt_rejects_unknown_tables_without_stamp(tmp_path):
    url=f'sqlite:///{tmp_path}/other.db';engine,_=database(url)
    with engine.begin() as conn:conn.execute(text('CREATE TABLE unrelated (id INTEGER PRIMARY KEY)'))
    with pytest.raises(ValueError,match='não corresponde'):upgrade(url,adopt_legacy=True)
    assert inspect(engine).get_table_names()==['unrelated'];engine.dispose()

def test_adopt_rejects_schema_drift_without_stamp(tmp_path):
    url=f'sqlite:///{tmp_path}/drift.db';engine,_=legacy_schema(url)
    with engine.begin() as conn:conn.execute(text('ALTER TABLE tenants ADD COLUMN unexpected INTEGER'))
    with pytest.raises(ValueError,match='divergente'):upgrade(url,adopt_legacy=True)
    assert 'alembic_version' not in inspect(engine).get_table_names();engine.dispose()

def test_postgres_sql_compiled_only():
    sql=postgres_sql()
    assert sql.startswith('BEGIN;')
    assert 'CREATE TABLE reconciliations' in sql
    assert 'FOREIGN KEY(request_id) REFERENCES inferences (id)' in sql
    assert "'0003_resellers'" in sql
    assert 'COMMIT;' in sql
    assert 'DROP TABLE' not in sql

def test_readiness_rejects_old_schema_revision(tmp_path):
    from app.main import create_app
    from app.config import Settings
    from fastapi.testclient import TestClient
    url=f'sqlite:///{tmp_path}/readiness.db';upgrade(url)
    app=create_app(Settings(database_url=url,provider_mode='mock'))
    with app.state.engine.begin() as conn:
        conn.execute(text("UPDATE alembic_version SET version_num='0001_initial'"))
    with TestClient(app) as client:
        assert client.get('/health/live').status_code==200
        assert client.get('/health/ready').status_code==503

def test_upgrade_v02_preserves_and_reconciles_legacy_reservation(tmp_path):
    from alembic import command
    from app.db import Inference
    from app.reconciliation import reconcile
    url=f'sqlite:///{tmp_path}/v02.db';engine,Session=database(url)
    with engine.begin() as conn:
        cfg=config();cfg.attributes['connection']=conn;command.upgrade(cfg,'0002_reconciliation')
    with Session.begin() as db:
        db.add(Tenant(id='legacy-wallet',balance=90000,token_balance=98000));db.flush()
        r=Inference(tenant_id='legacy-wallet',idem='old-reservation',fingerprint='a'*64,status='uncertain',reserved=10000,tokens_reserved=2000,created=1)
        db.add(r);db.flush();rid=r.id
    upgrade(url)
    reconcile(Session,rid,'refund','operator.local','d'*64)
    with Session() as db:
        t=db.get(Tenant,'legacy-wallet');assert t.balance==100000 and t.token_balance==100000
    engine.dispose()

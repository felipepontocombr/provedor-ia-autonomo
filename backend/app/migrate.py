"""Upgrade explícito; não é executado no startup do servidor."""
from io import StringIO
from pathlib import Path
from alembic import command
from alembic.config import Config
from alembic.migration import MigrationContext
from alembic.autogenerate import compare_metadata
from alembic.script import ScriptDirectory
from sqlalchemy import inspect
from .db import database

HEAD = '0002_reconciliation'

def config():
    return Config(str(Path(__file__).resolve().parents[1] / 'alembic.ini'))

def upgrade(url, adopt_legacy=False):
    engine, _ = database(url)
    try:
        with engine.begin() as connection:
            cfg=config();cfg.attributes['connection']=connection
            names=set(inspect(connection).get_table_names())
            if names and 'alembic_version' not in names:
                if not adopt_legacy:
                    raise ValueError('Banco não versionado. Faça backup e use --adopt-legacy somente para esquema 0.1.0 verificado.')
                revision=ScriptDirectory.from_config(cfg).get_revision('0001_initial')
                legacy=revision.module.legacy_metadata()
                if names != set(legacy.tables):
                    raise ValueError('Banco não corresponde às tabelas da versão 0.1.0; nenhuma adoção aplicada.')
                mc=MigrationContext.configure(connection, opts={'compare_type':True,'compare_server_default':True})
                if compare_metadata(mc,legacy):
                    raise ValueError('Esquema legado divergente; nenhuma adoção aplicada.')
                # compare_metadata não cobre CHECK/PK integralmente. Verificá-los explicitamente.
                inspector=inspect(connection)
                for name, table in legacy.tables.items():
                    expected_pk=[c.name for c in table.primary_key]
                    if inspector.get_pk_constraint(name)['constrained_columns'] != expected_pk:
                        raise ValueError('Chave primária legada divergente.')
                    checks={c.sqltext.text for c in table.constraints if hasattr(c,'sqltext')}
                    actual={c['sqltext'] for c in inspector.get_check_constraints(name)}
                    if checks != actual: raise ValueError('Constraints legadas divergentes.')
                command.stamp(cfg,'0001_initial')
            command.upgrade(cfg,'head')
    finally: engine.dispose()
    return HEAD

def postgres_sql():
    buffer=StringIO();cfg=config();cfg.output_buffer=buffer
    # Endereço sintético; offline não abre conexão nem consulta Settings/segredos.
    cfg.attributes['url']='postgresql+psycopg://offline/compile_only'
    command.upgrade(cfg,'head',sql=True)
    return buffer.getvalue()

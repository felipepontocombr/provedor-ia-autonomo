from alembic import context
from app.config import Settings
from app.db import Base, database
config = context.config

def online(connection):
    context.configure(connection=connection, target_metadata=Base.metadata, compare_type=True)
    with context.begin_transaction(): context.run_migrations()

if context.is_offline_mode():
    context.configure(url=config.attributes.get('url') or Settings().database_url,
                      target_metadata=Base.metadata, literal_binds=True, dialect_opts={'paramstyle':'named'})
    with context.begin_transaction(): context.run_migrations()
elif config.attributes.get('connection') is not None:
    online(config.attributes['connection'])
else:
    engine, _ = database(Settings().database_url)
    with engine.connect() as connection: online(connection)
    engine.dispose()

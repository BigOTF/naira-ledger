from alembic import context

from app.db.engine import metadata, postgres

with postgres().begin() as connection:
    context.configure(connection=connection, target_metadata=metadata)
    context.run_migrations()

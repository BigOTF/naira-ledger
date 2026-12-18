import sqlalchemy as sa
from alembic import op

revision = "003"
down_revision = "002"
metadata = sa.MetaData()
activity = sa.Table(
    "activity",
    metadata,
    sa.Column("day", sa.Text, primary_key=True),
    sa.Column("event", sa.Text, primary_key=True),
    sa.Column("outcome", sa.Text, primary_key=True),
    sa.Column("hits", sa.BigInteger, nullable=False),
    sa.Column("elapsed", sa.BigInteger, nullable=False),
    sa.Column("tokens", sa.BigInteger, nullable=False),
    sa.Column("reported", sa.BigInteger, nullable=False),
)


def upgrade():
    activity.create(op.get_bind())


def downgrade():
    activity.drop(op.get_bind())

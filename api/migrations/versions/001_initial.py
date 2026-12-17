import sqlalchemy as sa
from alembic import op

revision = "001"
down_revision = None

metadata = sa.MetaData()
users = sa.Table(
    "users",
    metadata,
    sa.Column("name", sa.Text, primary_key=True),
    sa.Column("owner", sa.Text, unique=True, nullable=False),
    sa.Column("salt", sa.LargeBinary, nullable=False),
    sa.Column("verifier", sa.LargeBinary, nullable=False),
)
sessions = sa.Table(
    "sessions",
    metadata,
    sa.Column("hash", sa.Text, primary_key=True),
    sa.Column("owner", sa.Text, index=True, nullable=False),
    sa.Column("expires", sa.BigInteger, nullable=False),
)
recovery = sa.Table(
    "recovery",
    metadata,
    sa.Column("owner", sa.Text, primary_key=True),
    sa.Column("digest", sa.Text, nullable=False),
)
limits = sa.Table(
    "auth_limits",
    metadata,
    sa.Column("bucket", sa.Text, primary_key=True),
    sa.Column("attempts", sa.Integer, nullable=False),
    sa.Column("expires", sa.BigInteger, nullable=False),
)
vault = sa.Table(
    "statements",
    metadata,
    sa.Column("id", sa.Text, primary_key=True),
    sa.Column("owner", sa.Text, index=True, nullable=False),
    sa.Column("expires", sa.BigInteger, index=True),
    sa.Column("payload", sa.LargeBinary, nullable=False),
)


def upgrade():
    metadata.create_all(op.get_bind(), checkfirst=False)


def downgrade():
    metadata.drop_all(op.get_bind())

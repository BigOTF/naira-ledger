import sqlalchemy as sa
from alembic import op

revision = "002"
down_revision = "001"
metadata = sa.MetaData()
mailboxes = sa.Table(
    "mailboxes",
    metadata,
    sa.Column("owner", sa.Text, primary_key=True),
    sa.Column("email", sa.Text),
    sa.Column("pending", sa.Text),
    sa.Column("challenge", sa.Text),
    sa.Column("verify_until", sa.BigInteger),
    sa.Column("reset_hash", sa.Text),
    sa.Column("reset_until", sa.BigInteger),
)


def upgrade():
    mailboxes.create(op.get_bind())


def downgrade():
    mailboxes.drop(op.get_bind())

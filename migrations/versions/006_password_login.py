"""Treat new email addresses as unverified account names."""

from alembic import op
from sqlalchemy import text

revision = "006"
down_revision = "005"


def upgrade() -> None:
    op.execute(
        "ALTER TABLE accounts ALTER COLUMN verified_at DROP DEFAULT, ALTER COLUMN verified_at DROP NOT NULL"
    )


def downgrade() -> None:
    op.execute("LOCK TABLE accounts IN ACCESS EXCLUSIVE MODE")
    if op.get_bind().scalar(
        text("SELECT EXISTS(SELECT FROM accounts WHERE verified_at IS NULL)")
    ):
        raise RuntimeError("Cannot downgrade while unverified accounts exist")
    op.execute(
        "ALTER TABLE accounts ALTER COLUMN verified_at SET NOT NULL, ALTER COLUMN verified_at SET DEFAULT now()"
    )

from alembic import op

revision = "005"
down_revision = "004"


def upgrade() -> None:
    op.execute("""CREATE TABLE accounts(
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),email text NOT NULL UNIQUE,
    password_hash text, role text NOT NULL DEFAULT 'viewer' CHECK(role IN ('viewer','operator','admin')),
    disabled boolean NOT NULL DEFAULT false,epoch bigint NOT NULL DEFAULT 0,
    verified_at timestamptz NOT NULL DEFAULT now())""")
    op.execute("""CREATE TABLE account_tokens(
    email text PRIMARY KEY,purpose text NOT NULL CHECK(purpose IN ('reset','verify')),
    digest text UNIQUE NOT NULL, expires timestamptz NOT NULL)""")
    op.execute("""CREATE TABLE account_identities(
    issuer text NOT NULL,subject text NOT NULL, account_id uuid NOT NULL REFERENCES accounts,
    PRIMARY KEY(issuer,subject), UNIQUE(account_id,issuer))""")


def downgrade() -> None:
    for table in ("account_identities", "account_tokens", "accounts"):
        op.drop_table(table)

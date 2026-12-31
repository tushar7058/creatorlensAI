"""Index immutable article text for multilingual discovery."""

from alembic import op

revision = "003"
down_revision = "002"


def upgrade() -> None:
    op.execute("""CREATE INDEX versions_search ON content_versions USING gin
      (to_tsvector('simple',title || ' ' || text_content))""")


def downgrade() -> None:
    op.drop_index("versions_search", table_name="content_versions")

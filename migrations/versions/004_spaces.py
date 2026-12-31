"""Keep fixture and versioned Google vectors side by side."""

from alembic import op

revision = "004"
down_revision = "003"


def upgrade() -> None:
    op.execute("ALTER TABLE content_embeddings ALTER COLUMN embedding TYPE vector")
    op.execute(
        "ALTER TABLE content_embeddings ADD CONSTRAINT dimension_guard CHECK (CASE WHEN embedding_model='fixture-hash-v1' THEN vector_dims(embedding)=64 WHEN embedding_model LIKE 'google/%' THEN split_part(embedding_model,'/',4)=vector_dims(embedding)::text ELSE vector_dims(embedding)=64 END)"
    )
    op.execute(
        "ALTER TABLE content_insights ADD COLUMN provider text NOT NULL DEFAULT 'fixture', ADD COLUMN fallback boolean NOT NULL DEFAULT false"
    )


def downgrade() -> None:
    op.execute(
        "DO $$ BEGIN IF EXISTS (SELECT FROM enrichment_work WHERE pipeline LIKE 'live/%') THEN RAISE EXCEPTION 'Retain revision 004 with live work'; END IF; END $$"
    )
    op.execute(
        "ALTER TABLE content_embeddings DROP CONSTRAINT dimension_guard, ALTER COLUMN embedding TYPE vector(64)"
    )
    op.execute(
        "ALTER TABLE content_insights DROP COLUMN provider, DROP COLUMN fallback"
    )

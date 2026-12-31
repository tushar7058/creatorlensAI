"""Version-scoped fixture processing and policy-aware eligibility."""

from alembic import op

revision = "002"
down_revision = "001"

DDL = """
CREATE EXTENSION IF NOT EXISTS vector;
CREATE TABLE enrichment_work(
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
 version_id uuid NOT NULL REFERENCES content_versions,
 policy_key text NOT NULL, pipeline text NOT NULL,
 state text NOT NULL CHECK(state IN ('pending','reserved','running','skipped','failed','succeeded')),
 attempts int NOT NULL DEFAULT 0, publications int NOT NULL DEFAULT 0,
 due timestamptz NOT NULL DEFAULT now(), repaired boolean NOT NULL DEFAULT false,
 error_code text, latency_ms int, UNIQUE(version_id,policy_key,pipeline), UNIQUE(id,version_id));
CREATE INDEX enrichment_due ON enrichment_work(due) WHERE state IN ('pending','reserved','running');
CREATE TABLE enrichment_links(job_id uuid REFERENCES ingestion_jobs, work_id uuid REFERENCES enrichment_work, PRIMARY KEY(job_id,work_id));
CREATE TABLE content_insights(
 work_id uuid PRIMARY KEY,content_version_id uuid NOT NULL,extractor_model text NOT NULL,
 schema_version text NOT NULL, attributes jsonb NOT NULL, source_uri text NOT NULL,
 FOREIGN KEY(work_id,content_version_id) REFERENCES enrichment_work(id,version_id));
CREATE TABLE content_embeddings(
 work_id uuid PRIMARY KEY,content_version_id uuid NOT NULL,embedding_model text NOT NULL,
 input_hash text NOT NULL,embedding vector(64) NOT NULL CHECK(vector_norm(embedding)>0),
 FOREIGN KEY(work_id,content_version_id) REFERENCES enrichment_work(id,version_id));
CREATE TABLE creator_profiles(creator_id uuid REFERENCES creators, revision bigint GENERATED ALWAYS AS IDENTITY,
 summary jsonb NOT NULL, evidence_refs uuid[] NOT NULL, computed_at timestamptz DEFAULT now(),
 PRIMARY KEY(creator_id,revision));
CREATE VIEW enrichment_inputs AS
SELECT i.id item,i.creator_id,i.current_version_id version_id,i.source_uri,v.content_hash,
 p.policy_key,p.analyze AND i.status='active' AS analyze,p.publish AND i.status='active' AS publish
FROM content_items i JOIN content_versions v ON v.id=i.current_version_id
JOIN creator_sources s ON s.id=i.source_id AND s.platform='fixture'
CROSS JOIN LATERAL (
 SELECT md5(coalesce(jsonb_agg(to_jsonb(r) ORDER BY r.id)::text,'')) policy_key,
 count(*) FILTER(WHERE content_id IS NULL AND purpose IN ('store_content','model_analysis'))=2
 AND bool_and(allowed AND revoked_at IS NULL AND basis='synthetic_demo')
 FILTER(WHERE purpose IN ('store_content','model_analysis')) AS analyze,
 count(*) FILTER(WHERE content_id IS NULL)=4 AND bool_and(allowed AND revoked_at IS NULL AND basis='synthetic_demo') AS publish
 FROM (SELECT DISTINCT ON (content_id,purpose) * FROM policy_records
 WHERE creator_id=i.creator_id AND (content_id IS NULL OR content_id=i.id)
 ORDER BY content_id,purpose,policy_version DESC) r
) p WHERE v.source_license='synthetic_demo';
"""


def upgrade() -> None:
    for sql in DDL.strip().rstrip(";").split(";"):
        op.execute(sql.strip())
    op.execute("""CREATE FUNCTION lock_policy_subject() RETURNS trigger LANGUAGE plpgsql AS $$
    BEGIN
      IF TG_OP='DELETE' THEN
        PERFORM id FROM creators WHERE id=OLD.creator_id FOR UPDATE;
        RETURN OLD;
      END IF;
      IF TG_OP='UPDATE' AND NEW.creator_id<>OLD.creator_id THEN
        RAISE EXCEPTION 'immutable subject';
      END IF;
      PERFORM id FROM creators WHERE id=NEW.creator_id FOR UPDATE;
      RETURN NEW;
    END $$""")
    op.execute("""CREATE TRIGGER policy_subject BEFORE INSERT OR UPDATE OR DELETE ON policy_records
    FOR EACH ROW EXECUTE FUNCTION lock_policy_subject()""")


def downgrade() -> None:
    op.execute("DROP TRIGGER policy_subject ON policy_records")
    op.execute("DROP FUNCTION lock_policy_subject()")
    op.execute("DROP VIEW enrichment_inputs")
    for table in (
        "creator_profiles",
        "content_embeddings",
        "content_insights",
        "enrichment_links",
        "enrichment_work",
    ):
        op.drop_table(table)

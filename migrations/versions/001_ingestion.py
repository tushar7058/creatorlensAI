from alembic import op

revision = "001"
down_revision = None

DDL = """
CREATE TABLE creators(id uuid PRIMARY KEY DEFAULT gen_random_uuid(), display_name text NOT NULL, canonical_handle text NOT NULL, created_at timestamptz DEFAULT now(), updated_at timestamptz DEFAULT now());
CREATE TABLE creator_sources(id uuid PRIMARY KEY DEFAULT gen_random_uuid(),creator_id uuid NOT NULL REFERENCES creators,platform text NOT NULL,external_creator_id text NOT NULL,source_uri text NOT NULL,sync_cursor text,last_synced_at timestamptz, UNIQUE(platform,external_creator_id), UNIQUE(id,creator_id));
CREATE TABLE content_items(id uuid PRIMARY KEY DEFAULT gen_random_uuid(), creator_id uuid NOT NULL REFERENCES creators,source_id uuid NOT NULL,external_content_id text NOT NULL,source_uri text NOT NULL,content_type text NOT NULL,published_at timestamptz NOT NULL,current_version_id uuid,status text NOT NULL DEFAULT 'active', FOREIGN KEY(source_id,creator_id) REFERENCES creator_sources(id,creator_id), UNIQUE(source_id,external_content_id), UNIQUE(id,creator_id));
CREATE INDEX items_creator ON content_items(creator_id);
CREATE INDEX items_date ON content_items(published_at);
CREATE INDEX items_version ON content_items(current_version_id);
CREATE TABLE content_versions(id uuid PRIMARY KEY DEFAULT gen_random_uuid(),content_id uuid NOT NULL REFERENCES content_items,content_hash text NOT NULL,title text NOT NULL,text_content text NOT NULL,metadata jsonb NOT NULL,observed_at timestamptz NOT NULL DEFAULT now(),source_license text NOT NULL, UNIQUE(content_id,content_hash), UNIQUE(id,content_id));
ALTER TABLE content_items ADD CONSTRAINT owned_version FOREIGN KEY(current_version_id,id) REFERENCES content_versions(id,content_id);
CREATE TABLE policy_records(id uuid PRIMARY KEY DEFAULT gen_random_uuid(),creator_id uuid NOT NULL REFERENCES creators,content_id uuid,purpose text NOT NULL CHECK(purpose IN ('store_content','model_analysis','discovery','disclose_evidence')),allowed boolean NOT NULL,policy_version int NOT NULL DEFAULT 1,basis text NOT NULL,recorded_at timestamptz NOT NULL DEFAULT now(),revoked_at timestamptz, FOREIGN KEY(content_id,creator_id) REFERENCES content_items(id,creator_id), UNIQUE NULLS NOT DISTINCT(creator_id,content_id,purpose,policy_version));
CREATE UNIQUE INDEX active_policy ON policy_records(creator_id,content_id,purpose) NULLS NOT DISTINCT WHERE revoked_at IS NULL;
CREATE TABLE ingestion_jobs(id uuid PRIMARY KEY DEFAULT gen_random_uuid(),idempotency_key text UNIQUE NOT NULL,request_hash text NOT NULL, corpus_hash text NOT NULL,status text NOT NULL DEFAULT 'queued' CHECK(status IN ('queued','running','retry_wait','failed','succeeded','partial_success')),attempt int NOT NULL DEFAULT 0,lease_until timestamptz,created_at timestamptz NOT NULL DEFAULT now(), started_at timestamptz,finished_at timestamptz,counters jsonb NOT NULL DEFAULT '{}',error_code text);
CREATE INDEX jobs_lease ON ingestion_jobs(status,lease_until);
CREATE TABLE ingestion_rejects(id uuid PRIMARY KEY DEFAULT gen_random_uuid(),job_id uuid NOT NULL REFERENCES ingestion_jobs,record_key text NOT NULL,reason_code text NOT NULL,safe_details jsonb DEFAULT '{}',UNIQUE(job_id,record_key));
CREATE TABLE outbox_events(id uuid PRIMARY KEY DEFAULT gen_random_uuid(),job_id uuid UNIQUE NOT NULL REFERENCES ingestion_jobs,event_kind text NOT NULL DEFAULT 'ingest',dedupe_key text UNIQUE NOT NULL,state text NOT NULL DEFAULT 'pending',attempts int NOT NULL DEFAULT 0,next_attempt_at timestamptz NOT NULL DEFAULT now());
CREATE INDEX due_events ON outbox_events(next_attempt_at) WHERE state!='done';
CREATE TABLE audit_events(id uuid PRIMARY KEY DEFAULT gen_random_uuid(),request_id uuid NOT NULL,event_type text NOT NULL,subject_id uuid NOT NULL,safe_details jsonb DEFAULT '{}',created_at timestamptz DEFAULT now());
"""


def upgrade() -> None:
    for statement in DDL.strip().rstrip(";").split(";"):
        op.execute(statement.strip())


def downgrade() -> None:
    op.execute("ALTER TABLE content_items DROP CONSTRAINT owned_version")
    for table in (
        "audit_events",
        "outbox_events",
        "ingestion_rejects",
        "ingestion_jobs",
        "policy_records",
        "content_versions",
        "content_items",
        "creator_sources",
        "creators",
    ):
        op.drop_table(table)

CREATE TABLE IF NOT EXISTS memory_facts (
    id UUID PRIMARY KEY,
    user_id VARCHAR(128) NOT NULL,
    text TEXT NOT NULL,
    text_hash VARCHAR(64) NOT NULL,
    source VARCHAR(32) NOT NULL DEFAULT 'auto',
    kind VARCHAR(32) NOT NULL DEFAULT 'fact',
    is_deleted BOOLEAN NOT NULL DEFAULT FALSE,
    metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_memory_user_text_hash UNIQUE (user_id, text_hash)
);

CREATE INDEX IF NOT EXISTS ix_memory_facts_user_id ON memory_facts (user_id);
CREATE INDEX IF NOT EXISTS ix_memory_facts_text_hash ON memory_facts (text_hash);

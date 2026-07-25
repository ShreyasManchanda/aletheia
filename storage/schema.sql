CREATE TABLE IF NOT EXISTS users (
    id SERIAL PRIMARY KEY,
    email VARCHAR(255) UNIQUE NOT NULL,
    role VARCHAR(50) NOT NULL DEFAULT 'user',
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS conversations (
    id SERIAL PRIMARY KEY,
    user_id INTEGER REFERENCES users(id) ON DELETE CASCADE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS messages (
    id SERIAL PRIMARY KEY,
    conversation_id INTEGER REFERENCES conversations(id) ON DELETE CASCADE,
    role VARCHAR(20) NOT NULL,
    content TEXT NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS scope_registry (
    scope_id VARCHAR(255) PRIMARY KEY,
    scope_name VARCHAR(255) NOT NULL,
    scope_type VARCHAR(50) NOT NULL,
    team_label VARCHAR(100),
    connector VARCHAR(50) NOT NULL,
    skip_session_linking BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    last_synced TIMESTAMP WITH TIME ZONE
);

CREATE TABLE IF NOT EXISTS permitted_scopes (
    user_id INTEGER REFERENCES users(id) ON DELETE CASCADE,
    scope_id VARCHAR(255) REFERENCES scope_registry(scope_id) ON DELETE CASCADE,
    synced_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    PRIMARY KEY (user_id, scope_id)
);

CREATE TABLE IF NOT EXISTS ingestion_state (
    chunk_id VARCHAR(255) PRIMARY KEY,
    source VARCHAR(50) NOT NULL,
    status VARCHAR(50) NOT NULL DEFAULT 'pending',
    content_hash VARCHAR(64),
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS entity_document_frequency (
    entity_normalized_name VARCHAR(255) PRIMARY KEY,
    document_count INTEGER NOT NULL DEFAULT 0,
    idf_score FLOAT,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS settings (
    key VARCHAR(255) PRIMARY KEY,
    value TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS processed_webhooks (
    event_id VARCHAR(255) PRIMARY KEY,
    processed_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_messages_conversation_id ON messages(conversation_id);
CREATE INDEX IF NOT EXISTS idx_permitted_scopes_user_id ON permitted_scopes(user_id);
CREATE INDEX IF NOT EXISTS idx_permitted_scopes_scope_id ON permitted_scopes(scope_id);
CREATE INDEX IF NOT EXISTS idx_ingestion_state_source ON ingestion_state(source);
CREATE INDEX IF NOT EXISTS idx_ingestion_state_status ON ingestion_state(status);
CREATE INDEX IF NOT EXISTS idx_entity_document_frequency_count ON entity_document_frequency(document_count);

INSERT INTO settings (key, value) VALUES ('corpus_size', '0');
INSERT INTO settings (key, value) VALUES ('tier_b_window_hours', '72');
INSERT INTO settings (key, value) VALUES ('slack_session_window_minutes', '30');
INSERT INTO settings (key, value) VALUES ('slack_semantic_split_threshold', '0.4');

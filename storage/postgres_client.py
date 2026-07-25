import os
import logging
from typing import Optional

import psycopg
import yaml

logger = logging.getLogger(__name__)


DEFAULT_DSN = os.environ.get(
    "DATABASE_URL",
    "postgresql://aletheia:aletheia@localhost:5432/aletheia"
)


class AletheiaPostgres:
    def __init__(self, dsn: str | None = None):
        self.dsn = dsn or DEFAULT_DSN
        self._conn: Optional[psycopg.Connection] = None
    
    def _get_conn(self) -> psycopg.Connection:
        if self._conn is None or self._conn.closed:
            self._conn = psycopg.connect(self.dsn)
        return self._conn
    
    def init_tables(self) -> None:
        conn = self._get_conn()
        with conn.cursor() as cur:
            cur.execute("""
                CREATE TABLE IF NOT EXISTS users (
                    id TEXT PRIMARY KEY,
                    email TEXT,
                    role TEXT,
                    created_at TIMESTAMPTZ DEFAULT NOW()
                )
            """)
            
            cur.execute("""
                CREATE TABLE IF NOT EXISTS conversations (
                    id SERIAL PRIMARY KEY,
                    user_id TEXT REFERENCES users(id) ON DELETE CASCADE,
                    created_at TIMESTAMPTZ DEFAULT NOW()
                )
            """)
            
            cur.execute("""
                CREATE TABLE IF NOT EXISTS messages (
                    id SERIAL PRIMARY KEY,
                    conversation_id INTEGER REFERENCES conversations(id) ON DELETE CASCADE,
                    role TEXT NOT NULL,
                    content TEXT NOT NULL,
                    created_at TIMESTAMPTZ DEFAULT NOW()
                )
            """)
            
            cur.execute("""
                CREATE TABLE IF NOT EXISTS scope_registry (
                    scope_id TEXT PRIMARY KEY,
                    scope_name TEXT NOT NULL,
                    scope_type TEXT NOT NULL,
                    team_label TEXT,
                    skip_session_linking BOOLEAN DEFAULT FALSE,
                    created_at TIMESTAMPTZ DEFAULT NOW()
                )
            """)
            
            cur.execute("""
                CREATE TABLE IF NOT EXISTS permitted_scopes (
                    user_id TEXT REFERENCES users(id) ON DELETE CASCADE,
                    scope_id TEXT REFERENCES scope_registry(scope_id) ON DELETE CASCADE,
                    synced_at TIMESTAMPTZ DEFAULT NOW(),
                    PRIMARY KEY (user_id, scope_id)
                )
            """)
            
            cur.execute("""
                CREATE TABLE IF NOT EXISTS ingestion_state (
                    chunk_id TEXT PRIMARY KEY,
                    source TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'pending',
                    content_hash TEXT,
                    created_at TIMESTAMPTZ DEFAULT NOW(),
                    updated_at TIMESTAMPTZ DEFAULT NOW()
                )
            """)
            
            cur.execute("""
                CREATE TABLE IF NOT EXISTS entity_document_frequency (
                    entity_normalized_name TEXT PRIMARY KEY,
                    document_count INTEGER NOT NULL DEFAULT 0,
                    idf_score FLOAT,
                    updated_at TIMESTAMPTZ DEFAULT NOW()
                )
            """)
            
            cur.execute("""
                CREATE TABLE IF NOT EXISTS settings (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                )
            """)
            
            cur.execute("""
                CREATE TABLE IF NOT EXISTS processed_webhooks (
                    event_id TEXT PRIMARY KEY,
                    processed_at TIMESTAMPTZ DEFAULT NOW()
                )
            """)
            
            cur.execute("""
                CREATE TABLE IF NOT EXISTS connector_credentials (
                    connector TEXT NOT NULL,
                    credential_key TEXT NOT NULL,
                    credential_value TEXT NOT NULL,
                    created_at TIMESTAMPTZ DEFAULT NOW(),
                    updated_at TIMESTAMPTZ DEFAULT NOW(),
                    PRIMARY KEY (connector, credential_key)
                )
            """)
            
            cur.execute("""
                INSERT INTO settings (key, value)
                VALUES ('corpus_size', '0'), ('tier_b_window_hours', '72'),
                       ('slack_session_window_minutes', '30'), ('slack_semantic_split_threshold', '0.4')
                ON CONFLICT (key) DO NOTHING
            """)
            
            cur.execute("""
                CREATE INDEX IF NOT EXISTS idx_messages_conversation_id ON messages(conversation_id)
            """)
            cur.execute("""
                CREATE INDEX IF NOT EXISTS idx_permitted_scopes_user_id ON permitted_scopes(user_id)
            """)
            cur.execute("""
                CREATE INDEX IF NOT EXISTS idx_permitted_scopes_scope_id ON permitted_scopes(scope_id)
            """)
            cur.execute("""
                CREATE INDEX IF NOT EXISTS idx_ingestion_state_source ON ingestion_state(source)
            """)
            cur.execute("""
                CREATE INDEX IF NOT EXISTS idx_ingestion_state_status ON ingestion_state(status)
            """)
            cur.execute("""
                CREATE INDEX IF NOT EXISTS idx_entity_document_frequency_count ON entity_document_frequency(document_count)
            """)
        
        conn.commit()
        logger.info("Postgres tables initialized")
    
    def get_user_scopes(self, user_id: str) -> list[str]:
        conn = self._get_conn()
        with conn.cursor() as cur:
            cur.execute(
                "SELECT scope_id FROM permitted_scopes WHERE user_id = %s",
                (user_id,)
            )
            return [row[0] for row in cur.fetchall()]
    
    def add_user_scope(self, user_id: str, scope_id: str) -> None:
        conn = self._get_conn()
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO permitted_scopes (user_id, scope_id)
                VALUES (%s, %s)
                ON CONFLICT (user_id, scope_id) DO NOTHING
                """,
                (user_id, scope_id)
            )
        conn.commit()
    
    def remove_user_scope(self, user_id: str, scope_id: str) -> None:
        conn = self._get_conn()
        with conn.cursor() as cur:
            cur.execute(
                "DELETE FROM permitted_scopes WHERE user_id = %s AND scope_id = %s",
                (user_id, scope_id)
            )
        conn.commit()

    def is_channel_skipping_session_linking(self, channel_name: str) -> bool:
        from shared.channel_id import channel_name_to_id

        scope_id = channel_name_to_id(channel_name)
        conn = self._get_conn()
        with conn.cursor() as cur:
            cur.execute(
                "SELECT skip_session_linking FROM scope_registry WHERE scope_id = %s",
                (scope_id,),
            )
            row = cur.fetchone()
            return bool(row[0]) if row else False
    
    def seed_scope_registry(self, yaml_path: str | None = None) -> None:
        from shared.channel_id import channel_name_to_id
        
        if yaml_path is None:
            yaml_path = os.path.join(
                os.path.dirname(os.path.dirname(__file__)),
                "aletheia-entities.yaml"
            )
        
        try:
            with open(yaml_path, "r", encoding="utf-8") as f:
                config = yaml.safe_load(f)
        except FileNotFoundError:
            logger.warning(f"Entity config not found: {yaml_path}")
            return
        
        scope_mappings = config.get("scope_mappings", {})
        if not scope_mappings:
            logger.warning("No scope_mappings in config")
            return
        
        conn = self._get_conn()
        with conn.cursor() as cur:
            for team_label, mapping in scope_mappings.items():
                slack_channels = mapping.get("slack_channels", [])
                for channel_name in slack_channels:
                    scope_id = channel_name_to_id(channel_name)
                    cur.execute(
                        """
                        INSERT INTO scope_registry (scope_id, scope_name, scope_type, team_label)
                        VALUES (%s, %s, %s, %s)
                        ON CONFLICT (scope_id) DO NOTHING
                        """,
                        (scope_id, channel_name, "slack_channel", team_label)
                    )
                
                jira_projects = mapping.get("jira_projects", [])
                for project_key in jira_projects:
                    cur.execute(
                        """
                        INSERT INTO scope_registry (scope_id, scope_name, scope_type, team_label)
                        VALUES (%s, %s, %s, %s)
                        ON CONFLICT (scope_id) DO NOTHING
                        """,
                        (project_key, project_key, "jira_project", team_label)
                    )
                
                github_repos = mapping.get("github_repos", [])
                for repo_name in github_repos:
                    cur.execute(
                        """
                        INSERT INTO scope_registry (scope_id, scope_name, scope_type, team_label)
                        VALUES (%s, %s, %s, %s)
                        ON CONFLICT (scope_id) DO NOTHING
                        """,
                        (repo_name, repo_name, "github_repo", team_label)
                    )
        
        conn.commit()
        logger.info("Scope registry seeded")
    
    def seed_demo_users(self) -> None:
        yaml_path = os.path.join(
            os.path.dirname(os.path.dirname(__file__)),
            "aletheia-entities.yaml"
        )
        
        try:
            with open(yaml_path, "r", encoding="utf-8") as f:
                config = yaml.safe_load(f)
        except FileNotFoundError:
            logger.warning(f"Entity config not found: {yaml_path}")
            return
        
        scope_mappings = config.get("scope_mappings", {})
        if not scope_mappings:
            return
        
        from shared.channel_id import channel_name_to_id
        
        conn = self._get_conn()
        with conn.cursor() as cur:
            for team_label in scope_mappings:
                user_id = f"{team_label}_user"
                cur.execute(
                    """
                    INSERT INTO users (id, email, role)
                    VALUES (%s, %s, 'user')
                    ON CONFLICT (id) DO NOTHING
                    """,
                    (user_id, f"{team_label}@example.com")
                )
            
            cur.execute(
                """
                INSERT INTO users (id, email, role)
                VALUES ('admin_user', 'admin@example.com', 'admin')
                ON CONFLICT (id) DO NOTHING
                """
            )
            
            team_scopes: dict[str, list[str]] = {}
            all_scopes: list[str] = []
            
            for team_label, mapping in scope_mappings.items():
                if team_label not in team_scopes:
                    team_scopes[team_label] = []
                
                slack_channels = mapping.get("slack_channels", [])
                for channel_name in slack_channels:
                    scope_id = channel_name_to_id(channel_name)
                    all_scopes.append(scope_id)
                    team_scopes[team_label].append(scope_id)
                
                jira_projects = mapping.get("jira_projects", [])
                for project_key in jira_projects:
                    all_scopes.append(project_key)
                    team_scopes[team_label].append(project_key)
                
                github_repos = mapping.get("github_repos", [])
                for repo_name in github_repos:
                    all_scopes.append(repo_name)
                    team_scopes[team_label].append(repo_name)
            
            for team_label, scopes in team_scopes.items():
                user_id = f"{team_label}_user"
                for scope_id in scopes:
                    cur.execute(
                        """
                        INSERT INTO permitted_scopes (user_id, scope_id)
                        VALUES (%s, %s)
                        ON CONFLICT (user_id, scope_id) DO NOTHING
                        """,
                        (user_id, scope_id)
                    )
            
            for scope_id in all_scopes:
                cur.execute(
                    """
                    INSERT INTO permitted_scopes (user_id, scope_id)
                    VALUES ('admin_user', %s)
                    ON CONFLICT (user_id, scope_id) DO NOTHING
                    """,
                    (scope_id,)
                )
        
        conn.commit()
        logger.info("Demo users seeded")
    
    def get_credential(self, connector: str, credential_key: str) -> str | None:
        conn = self._get_conn()
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT credential_value FROM connector_credentials
                WHERE connector = %s AND credential_key = %s
                """,
                (connector, credential_key)
            )
            result = cur.fetchone()
            return result[0] if result else None
    
    def set_credential(self, connector: str, credential_key: str, credential_value: str) -> None:
        conn = self._get_conn()
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO connector_credentials (connector, credential_key, credential_value)
                VALUES (%s, %s, %s)
                ON CONFLICT (connector, credential_key)
                DO UPDATE SET credential_value = %s, updated_at = NOW()
                """,
                (connector, credential_key, credential_value, credential_value)
            )
        conn.commit()
    
    def delete_credential(self, connector: str, credential_key: str) -> None:
        conn = self._get_conn()
        with conn.cursor() as cur:
            cur.execute(
                """
                DELETE FROM connector_credentials
                WHERE connector = %s AND credential_key = %s
                """,
                (connector, credential_key)
            )
        conn.commit()
    
    def health_check(self) -> bool:
        try:
            conn = self._get_conn()
            with conn.cursor() as cur:
                cur.execute("SELECT 1")
                return True
        except Exception as e:
            logger.error(f"Postgres health check failed: {e}")
            return False
    
    def create_conversation(self, user_id: str) -> int:
        conn = self._get_conn()
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO conversations (user_id)
                VALUES (%s)
                RETURNING id
                """,
                (user_id,)
            )
            conv_id = cur.fetchone()[0]
        conn.commit()
        return conv_id
    
    def get_conversation_messages(self, conversation_id: int, limit: int = 8) -> list[dict]:
        conn = self._get_conn()
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT role, content
                FROM messages
                WHERE conversation_id = %s
                ORDER BY created_at DESC
                LIMIT %s
                """,
                (conversation_id, limit)
            )
            rows = cur.fetchall()
            rows.reverse()
            return [{"role": row[0], "content": row[1]} for row in rows]
    
    def add_message(self, conversation_id: int, role: str, content: str) -> None:
        conn = self._get_conn()
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO messages (conversation_id, role, content)
                VALUES (%s, %s, %s)
                """,
                (conversation_id, role, content)
            )
        conn.commit()
    
    def close(self) -> None:
        if self._conn and not self._conn.closed:
            self._conn.close()
            self._conn = None


_postgres_instance: Optional[AletheiaPostgres] = None


def get_postgres() -> AletheiaPostgres:
    global _postgres_instance
    if _postgres_instance is None:
        _postgres_instance = AletheiaPostgres()
    return _postgres_instance

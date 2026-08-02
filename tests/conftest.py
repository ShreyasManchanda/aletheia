import os
import jwt
import pytest
from datetime import datetime, timezone
from uuid import uuid4

from httpx import AsyncClient, ASGITransport
import pytest_asyncio

os.environ["JWT_SECRET"] = "test-secret-key"
os.environ["QDRANT_URL"] = os.environ.get("QDRANT_URL", "http://localhost:6333")
os.environ["DATABASE_URL"] = os.environ.get("DATABASE_URL", "postgresql://aletheia:aletheia@localhost:5432/aletheia")
os.environ["NEO4J_URL"] = os.environ.get("NEO4J_URL", "bolt://localhost:7687")
os.environ["NEO4J_PASSWORD"] = os.environ.get("NEO4J_PASSWORD", "aletheia_password")
# Demo mode keeps unsigned webhooks usable in local test runs (compat with existing flows)
os.environ.setdefault("DEMO_MODE", "true")

# Tests use a dedicated collection — never touch production data
TEST_COLLECTION_NAME = "aletheia_chunks_test"
os.environ.setdefault("QDRANT_COLLECTION", TEST_COLLECTION_NAME)

if (
    os.environ.get("ALLOW_DESTRUCTIVE_TESTS") != "1"
    and os.environ["QDRANT_COLLECTION"] == TEST_COLLECTION_NAME
    and os.environ["QDRANT_URL"] in ("http://localhost:6333", "http://localhost:6333/")
):
    pass  # safe — using test collection on localhost
elif os.environ["QDRANT_COLLECTION"] == "aletheia_chunks":
    raise RuntimeError(
        "Refusing to run tests against production collection 'aletheia_chunks'. "
        "Set QDRANT_COLLECTION=aletheia_chunks_test or set ALLOW_DESTRUCTIVE_TESTS=1 to override."
    )

from api.main import app
from storage.qdrant_client import get_qdrant, COLLECTION_NAME
from storage.postgres_client import get_postgres


JWT_SECRET = "test-secret-key"
JWT_ALGORITHM = "HS256"

# Stable UUID point IDs (Qdrant requires UUID or int) for reciprocal RBAC assertions
TEST_ENG_CHUNK_ID = "aaaaaaaa-bbbb-4ccc-8ddd-eeeeeeeeeee1"
TEST_HR_CHUNK_ID = "aaaaaaaa-bbbb-4ccc-8ddd-eeeeeeeeeee2"
TEST_SLACK_ENG_CHUNK_ID = "aaaaaaaa-bbbb-4ccc-8ddd-eeeeeeeeeee3"


def generate_token(user_id: str) -> str:
    return jwt.encode({"sub": user_id}, JWT_SECRET, algorithm=JWT_ALGORITHM)


ENGINEERING_TOKEN = generate_token("engineering_user")
HR_TOKEN = generate_token("hr_user")
ADMIN_TOKEN = generate_token("admin_user")


@pytest_asyncio.fixture(scope="session")
async def client():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac


@pytest.fixture(scope="session")
def auth_headers_engineering():
    return {"Authorization": f"Bearer {ENGINEERING_TOKEN}"}


@pytest.fixture(scope="session")
def auth_headers_hr():
    return {"Authorization": f"Bearer {HR_TOKEN}"}


@pytest.fixture(scope="session")
def auth_headers_admin():
    return {"Authorization": f"Bearer {ADMIN_TOKEN}"}


@pytest.fixture(scope="session")
def engineering_scopes():
    # Must match channel_name_to_id() output from aletheia-entities.yaml
    return [
        "Cincidents", "Cengineering", "Cbackend", "Cdeployments", "Cgeneral",
        "KAFKA", "apache/kafka",
    ]


@pytest.fixture(scope="session")
def hr_scopes():
    return ["Chrprivate", "Cpeopleops"]


@pytest_asyncio.fixture(scope="session", autouse=True)
async def seed_test_data():
    qdrant = get_qdrant()
    qdrant.ensure_collection()
    
    pg = get_postgres()
    pg.init_tables()
    pg.seed_scope_registry()
    pg.seed_demo_users()
    
    test_chunks = [
        {
            "chunk_id": TEST_ENG_CHUNK_ID,
            "text": "Engineering test chunk about Kafka broker configuration",
            "source_scope": "KAFKA",
            "source_scope_name": "KAFKA",
            "source": "jira",
            "source_doc_id": "KAFKA-TEST-1",
            "source_native_id": "KAFKA-TEST-1",
        },
        {
            "chunk_id": TEST_HR_CHUNK_ID,
            "text": "HR test chunk about employee benefits",
            "source_scope": "Chrprivate",
            "source_scope_name": "#hr-private",
            "source": "slack",
            "source_doc_id": "Chrprivate_test",
            "source_native_id": "Chrprivate_test",
        },
        {
            "chunk_id": TEST_SLACK_ENG_CHUNK_ID,
            "text": "Slack engineering discussion about deployment",
            "source_scope": "Cincidents",
            "source_scope_name": "#incidents",
            "source": "slack",
            "source_doc_id": "Cincidents_test",
            "source_native_id": "Cincidents_test",
        },
    ]
    
    test_chunk_ids = []
    
    for chunk_data in test_chunks:
        embedding = qdrant.embed(chunk_data["text"])
        from qdrant_client.http.models import PointStruct
        point = PointStruct(
            id=chunk_data["chunk_id"],
            vector=embedding,
            payload={
                "chunk_id": chunk_data["chunk_id"],
                "source": chunk_data["source"],
                "source_doc_id": chunk_data["source_doc_id"],
                "source_native_id": chunk_data["source_native_id"],
                "source_scope": chunk_data["source_scope"],
                "source_scope_name": chunk_data["source_scope_name"],
                "first_150_chars": chunk_data["text"][:150],
                "text": chunk_data["text"],
                "created_at": datetime.now(timezone.utc).isoformat(),
                "superseded": False,
                "version": 1,
                "author_email": "test@example.com",
                "mentioned_ticket_ids": [],
                "mentioned_issue_refs": [],
                "entities": [],
            },
        )
        qdrant.client.upsert(collection_name=COLLECTION_NAME, points=[point])
        test_chunk_ids.append(chunk_data["chunk_id"])
    
    yield test_chunk_ids
    
    for chunk_id in test_chunk_ids:
        try:
            qdrant.client.delete(collection_name=COLLECTION_NAME, points_selector=[chunk_id])
        except Exception:
            pass

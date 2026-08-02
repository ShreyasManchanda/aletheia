import pytest

from storage.postgres_client import get_postgres
from tests.conftest import TEST_ENG_CHUNK_ID, TEST_HR_CHUNK_ID


pytestmark = pytest.mark.asyncio


class TestRBAC:
    
    async def test_engineering_sees_engineering_chunks(
        self, client, auth_headers_engineering, engineering_scopes, seed_test_data
    ):
        response = await client.post(
            "/ask?query=Kafka+broker+configuration&top_k=10",
            headers=auth_headers_engineering,
        )
        
        assert response.status_code == 200
        data = response.json()
        
        assert data["total"] >= 1, "Should return at least one result"
        
        for source in data["sources"]:
            assert source.get("source_scope") in engineering_scopes, \
                f"Engineering user should only see engineering-scoped chunks, got scope: {source.get('source_scope')}"

        chunk_ids = {s.get("chunk_id") for s in data["sources"]}
        assert TEST_ENG_CHUNK_ID in chunk_ids or any(
            s.get("source_scope") == "KAFKA" for s in data["sources"]
        ), "Engineering should retrieve the seeded KAFKA chunk (or same-scope hit)"
    
    async def test_hr_does_not_see_engineering_chunks(
        self, client, auth_headers_hr, hr_scopes, seed_test_data
    ):
        response = await client.post(
            "/ask?query=Kafka+broker+configuration&top_k=10",
            headers=auth_headers_hr,
        )
        
        assert response.status_code == 200
        data = response.json()
        
        for source in data["sources"]:
            assert source.get("source_scope") in hr_scopes, \
                f"HR user must not see non-HR scopes, got: {source.get('source_scope')}"
            assert source.get("chunk_id") != TEST_ENG_CHUNK_ID, \
                "HR user should not see engineering test chunk"
            assert source.get("source_scope") != "KAFKA", \
                "HR user should not see KAFKA-scoped chunks"

    async def test_engineering_does_not_see_hr_chunks(
        self, client, auth_headers_engineering, engineering_scopes, seed_test_data
    ):
        response = await client.post(
            "/ask?query=employee+benefits&top_k=10",
            headers=auth_headers_engineering,
        )
        assert response.status_code == 200
        data = response.json()
        for source in data["sources"]:
            assert source.get("chunk_id") != TEST_HR_CHUNK_ID
            assert source.get("source_scope") != "Chrprivate"
            assert source.get("source_scope") in engineering_scopes

    async def test_hr_sees_hr_chunks(self, client, auth_headers_hr, hr_scopes, seed_test_data):
        response = await client.post(
            "/ask?query=employee+benefits&top_k=10",
            headers=auth_headers_hr,
        )
        assert response.status_code == 200
        data = response.json()
        assert data["total"] >= 1, "HR should retrieve at least one HR-scoped chunk"
        chunk_ids = {s.get("chunk_id") for s in data["sources"]}
        assert TEST_HR_CHUNK_ID in chunk_ids or any(
            s.get("source_scope") == "Chrprivate" for s in data["sources"]
        )
        for source in data["sources"]:
            assert source.get("source_scope") in hr_scopes
    
    async def test_admin_sees_all(self, client, auth_headers_admin, seed_test_data):
        response = await client.post(
            "/ask?query=test&top_k=20",
            headers=auth_headers_admin,
        )
        
        assert response.status_code == 200
        data = response.json()
        
        assert data["total"] >= 1, "Admin should see at least one test chunk"
    
    async def test_missing_auth_header(self, client):
        response = await client.post(
            "/ask?query=test&top_k=5",
        )
        
        assert response.status_code == 401
    
    async def test_empty_token(self, client):
        response = await client.post(
            "/ask?query=test&top_k=5",
            headers={"Authorization": "Bearer "},
        )
        
        assert response.status_code == 401
    
    async def test_get_user_scopes_postgres(self):
        pg = get_postgres()
        
        scopes = pg.get_user_scopes("engineering_user")
        
        assert len(scopes) >= 1, "Engineering user should have at least one scope"
        
        expected_scopes = [
            "Cincidents", "Cengineering", "Cbackend", "Cdeployments", "Cgeneral",
            "KAFKA", "apache/kafka",
        ]
        for expected in expected_scopes:
            assert expected in scopes, f"Engineering user should have scope {expected}"
    
    async def test_scope_registry_populated(self):
        pg = get_postgres()
        
        conn = pg._get_conn()
        with conn.cursor() as cur:
            cur.execute("SELECT COUNT(*) FROM scope_registry")
            count = cur.fetchone()[0]
        
        assert count >= 8, f"Scope registry should have at least 8 scopes, got {count}"

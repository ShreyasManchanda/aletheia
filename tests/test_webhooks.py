"""Webhook signature verification — fail-closed when secrets set; demo bypass when unset."""
import hashlib
import hmac
import os
from unittest.mock import patch

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

from api.main import app


pytestmark = pytest.mark.asyncio


@pytest_asyncio.fixture
async def webhook_client():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac


async def test_jira_webhook_accepted_in_demo_without_secret(webhook_client):
    with patch.dict(os.environ, {"DEMO_MODE": "true", "JIRA_WEBHOOK_SECRET": ""}, clear=False):
        with patch("api.routes.ingest.push_to_stream", return_value="evt-1"):
            resp = await webhook_client.post("/ingest/webhook/jira", json={"issue": {"key": "KAFKA-1"}})
    assert resp.status_code == 200
    assert resp.json()["status"] == "queued"


async def test_jira_webhook_rejected_without_secret_outside_demo(webhook_client):
    with patch.dict(
        os.environ,
        {"DEMO_MODE": "false", "ALLOW_INSECURE_WEBHOOKS": "0", "JIRA_WEBHOOK_SECRET": ""},
        clear=False,
    ):
        resp = await webhook_client.post("/ingest/webhook/jira", json={"issue": {"key": "KAFKA-1"}})
    assert resp.status_code == 503


async def test_jira_webhook_valid_shared_secret(webhook_client):
    secret = "jira-test-secret"
    with patch.dict(os.environ, {"JIRA_WEBHOOK_SECRET": secret, "DEMO_MODE": "false"}, clear=False):
        with patch("api.routes.ingest.push_to_stream", return_value="evt-2"):
            resp = await webhook_client.post(
                "/ingest/webhook/jira",
                content=b'{"ok":true}',
                headers={
                    "Content-Type": "application/json",
                    "X-Aletheia-Webhook-Secret": secret,
                },
            )
    assert resp.status_code == 200


async def test_github_webhook_bad_signature(webhook_client):
    secret = "gh-secret"
    with patch.dict(os.environ, {"GITHUB_WEBHOOK_SECRET": secret, "DEMO_MODE": "false"}, clear=False):
        resp = await webhook_client.post(
            "/ingest/webhook/github",
            content=b'{"action":"opened"}',
            headers={
                "Content-Type": "application/json",
                "X-Hub-Signature-256": "sha256=deadbeef",
            },
        )
    assert resp.status_code == 401


async def test_github_webhook_good_signature(webhook_client):
    secret = "gh-secret"
    body = b'{"action":"opened"}'
    sig = "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
    with patch.dict(os.environ, {"GITHUB_WEBHOOK_SECRET": secret, "DEMO_MODE": "false"}, clear=False):
        with patch("api.routes.ingest.push_to_stream", return_value="evt-3"):
            resp = await webhook_client.post(
                "/ingest/webhook/github",
                content=body,
                headers={
                    "Content-Type": "application/json",
                    "X-Hub-Signature-256": sig,
                },
            )
    assert resp.status_code == 200


async def test_slack_webhook_good_signature(webhook_client):
    secret = "slack-secret"
    body = b'{"type":"event_callback"}'
    ts = "1234567890"
    base = f"v0:{ts}:{body.decode()}".encode()
    sig = "v0=" + hmac.new(secret.encode(), base, hashlib.sha256).hexdigest()
    with patch.dict(os.environ, {"SLACK_SIGNING_SECRET": secret, "DEMO_MODE": "false"}, clear=False):
        with patch("api.routes.ingest.push_to_stream", return_value="evt-4"):
            resp = await webhook_client.post(
                "/ingest/webhook/slack",
                content=body,
                headers={
                    "Content-Type": "application/json",
                    "X-Slack-Signature": sig,
                    "X-Slack-Request-Timestamp": ts,
                },
            )
    assert resp.status_code == 200

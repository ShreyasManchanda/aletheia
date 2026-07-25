import os
import logging

from setup.state import SetupState


logger = logging.getLogger(__name__)


CONNECTORS = ["slack", "jira", "github"]


async def phase_1_oauth(state: SetupState) -> SetupState:
    oauth_tokens: dict[str, str] = {}
    oauth_status: dict[str, str] = {}
    
    for connector in CONNECTORS:
        token = os.environ.get(f"{connector.upper()}_TOKEN", "")
        
        if not token:
            logger.warning(f"No token found for {connector}")
            oauth_status[connector] = "missing"
            continue
        
        oauth_tokens[connector] = token
        
        test_ok = await _test_connector(connector, token)
        if test_ok:
            oauth_status[connector] = "ok"
        else:
            oauth_status[connector] = "fail"
    
    from storage.postgres_client import get_postgres
    pg = get_postgres()
    
    for connector, token in oauth_tokens.items():
        pg.set_credential(connector, "token", token)
    
    has_error = any(s in ("fail", "missing") for s in oauth_status.values())
    error = "" if not has_error else f"OAuth failed: {oauth_status}"
    
    return {
        **state,
        "oauth_tokens": oauth_tokens,
        "oauth_status": oauth_status,
        "phase": 1,
        "error": error,
    }


async def _test_connector(connector: str, token: str) -> bool:
    try:
        if connector == "slack":
            return await _test_slack(token)
        elif connector == "jira":
            return await _test_jira(token)
        elif connector == "github":
            return await _test_github(token)
        return False
    except Exception as e:
        logger.error(f"Connector test failed for {connector}: {e}")
        return False


async def _test_slack(token: str) -> bool:
    if not token or token == "your-slack-token":
        return False
    
    if os.environ.get("DEMO_MODE") == "true":
        return True
    
    try:
        import httpx
        async with httpx.AsyncClient() as client:
            resp = await client.get(
                "https://slack.com/api/auth.test",
                headers={"Authorization": f"Bearer {token}"},
                timeout=10,
            )
            data = resp.json()
            return data.get("ok", False)
    except Exception as e:
        logger.warning(f"Slack API test failed: {e}")
        return False


async def _test_jira(token: str) -> bool:
    if not token or token == "your-jira-token":
        return False
    
    try:
        import httpx
        async with httpx.AsyncClient() as client:
            jira_url = os.environ.get("JIRA_URL", "https://issues.apache.org/jira")
            resp = await client.get(
                f"{jira_url}/rest/api/2/myself",
                headers={"Authorization": f"Bearer {token}"},
                timeout=10,
            )
            return resp.status_code < 400
    except Exception as e:
        logger.warning(f"Jira API test failed: {e}")
        return False


async def _test_github(token: str) -> bool:
    if not token or token == "your-github-token":
        return False
    
    try:
        import httpx
        async with httpx.AsyncClient() as client:
            resp = await client.get(
                "https://api.github.com/user",
                headers={"Authorization": f"token {token}"},
                timeout=10,
            )
            return resp.status_code == 200
    except Exception as e:
        logger.warning(f"GitHub API test failed: {e}")
        return False

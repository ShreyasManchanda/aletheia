import asyncio
import logging
import os
from uuid import uuid4

from setup.state import SetupState


logger = logging.getLogger(__name__)


async def phase_3_user_permission(state: SetupState) -> SetupState:
    users: dict[str, dict] = {}
    unmatched_users: list[str] = []
    
    slack_users = await _fetch_slack_users()
    for user_id, user_data in slack_users.items():
        users[user_id] = user_data
    
    jira_members = await _fetch_jira_members()
    for project_key, member_emails in jira_members.items():
        for email in member_emails:
            matched = False
            for user_id, user_data in users.items():
                if user_data.get("email", "").lower() == email.lower():
                    user_data.setdefault("jira_projects", []).append(project_key)
                    matched = True
                    break
            if not matched and email:
                unmatched_users.append(f"jira:{email}")
    
    await _populate_database(users)
    
    user_count = len(users)
    
    return {
        **state,
        "user_count": user_count,
        "unmatched_users": unmatched_users[:50],
        "phase": 3,
        "error": "" if user_count > 0 else "No users synced",
    }


async def _fetch_slack_users() -> dict[str, dict]:
    slack_token = os.environ.get("SLACK_TOKEN", "")
    
    if os.environ.get("DEMO_MODE") == "true" or not slack_token:
        return {
            "engineering_user": {
                "email": "engineering@example.com",
                "name": "Engineering User",
                "slack_channels": ["incidents", "engineering", "payments", "deployments"],
            },
            "hr_user": {
                "email": "hr@example.com",
                "name": "HR User",
                "slack_channels": ["hr-private", "people-ops"],
            },
            "admin_user": {
                "email": "admin@example.com",
                "name": "Admin User",
                "slack_channels": [],
                "is_admin": True,
            },
        }
    
    users: dict[str, dict] = {}
    
    try:
        import httpx
        async with httpx.AsyncClient() as client:
            cursor = None
            while True:
                params = {"limit": 200}
                if cursor:
                    params["cursor"] = cursor
                
                resp = await client.get(
                    "https://slack.com/api/users.list",
                    headers={"Authorization": f"Bearer {slack_token}"},
                    params=params,
                    timeout=30,
                )
                data = resp.json()
                
                if not data.get("ok"):
                    logger.warning(f"Failed to fetch Slack users: {data.get('error')}")
                    break
                
                for member in data.get("members", []):
                    if member.get("deleted") or member.get("is_bot"):
                        continue
                    
                    user_id = member.get("id")
                    profile = member.get("profile", {})
                    email = profile.get("email", "")
                    name = profile.get("display_name") or profile.get("real_name") or member.get("name", "")
                    
                    users[user_id] = {
                        "email": email.lower(),
                        "name": name,
                        "slack_channels": [],
                    }
                
                metadata = data.get("response_metadata", {})
                cursor = metadata.get("next_cursor")
                if not cursor:
                    break
            
            channels = await _fetch_slack_channels(client, slack_token)
            for channel_name, member_ids in channels.items():
                for mid in member_ids:
                    if mid in users:
                        users[mid].setdefault("slack_channels", []).append(channel_name)
    except Exception as e:
        logger.warning(f"Error fetching Slack users: {e}")
    
    return users


async def _fetch_slack_channels(client, slack_token: str) -> dict[str, list[str]]:
    channels: dict[str, list[str]] = {}
    
    try:
        cursor = None
        while True:
            params = {"limit": 200, "types": "public_channel,private_channel"}
            if cursor:
                params["cursor"] = cursor
            
            resp = await client.get(
                "https://slack.com/api/conversations.list",
                headers={"Authorization": f"Bearer {slack_token}"},
                params=params,
                timeout=30,
            )
            data = resp.json()
            
            if not data.get("ok"):
                break
            
            channel_list = data.get("channels", [])
            for ch in channel_list:
                channel_id = ch.get("id")
                channel_name = ch.get("name")
                
                if not channel_id:
                    continue
                
                members_resp = await client.get(
                    "https://slack.com/api/conversations.members",
                    headers={"Authorization": f"Bearer {slack_token}"},
                    params={"channel": channel_id, "limit": 200},
                    timeout=30,
                )
                member_data = members_resp.json()
                if member_data.get("ok"):
                    channels[channel_name] = member_data.get("members", [])
            
            metadata = data.get("response_metadata", {})
            cursor = metadata.get("next_cursor")
            if not cursor:
                break
    except Exception as e:
        logger.warning(f"Error fetching Slack channels: {e}")
    
    return channels


async def _fetch_jira_members() -> dict[str, list[str]]:
    projects: dict[str, list[str]] = {}
    
    projects["KAFKA"] = ["engineering@example.com"]
    
    return projects


async def _populate_database(users: dict[str, dict]) -> None:
    from storage.postgres_client import get_postgres
    from shared.channel_id import channel_name_to_id
    
    pg = get_postgres()
    conn = pg._get_conn()
    
    user_ids_seen = set()
    admin_user_created = False
    
    with conn.cursor() as cur:
        for user_id, user_data in users.items():
            email = user_data.get("email", "")
            name = user_data.get("name", "")
            is_admin = user_data.get("is_admin", False)
            
            if user_id.startswith("U") or user_id in ("engineering_user", "hr_user"):
                user_key = user_id
            else:
                user_key = email.split("@")[0] if email else f"user_{uuid4().hex[:8]}"
            
            user_ids_seen.add(user_key)
            
            role = "admin" if is_admin else "user"
            
            cur.execute(
                """
                INSERT INTO users (id, email, role)
                VALUES (%s, %s, %s)
                ON CONFLICT (id) DO UPDATE SET email = %s, role = %s
                """,
                (user_key, email, role, email, role)
            )
            
            if is_admin:
                admin_user_created = True
        
        conn.commit()
    
    for user_id, user_data in users.items():
        email = user_data.get("email", "")
        is_admin = user_data.get("is_admin", False)
        
        if user_id.startswith("U") or user_id in ("engineering_user", "hr_user"):
            user_key = user_id
        else:
            user_key = email.split("@")[0] if email else f"user_{uuid4().hex[:8]}"
        
        slack_channels = user_data.get("slack_channels", [])
        for channel_name in slack_channels:
            scope_id = channel_name_to_id(f"#{channel_name}")
            pg.add_user_scope(user_key, scope_id)
        
        jira_projects = user_data.get("jira_projects", [])
        for project_key in jira_projects:
            pg.add_user_scope(user_key, project_key)
    
    if not admin_user_created and user_ids_seen:
        admin_id = "admin_user"
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO users (id, email, role)
                VALUES (%s, %s, %s)
                ON CONFLICT (id) DO NOTHING
                """,
                (admin_id, "admin@example.com", "admin")
            )
        conn.commit()

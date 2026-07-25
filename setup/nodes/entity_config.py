import asyncio
import json
import logging
import os
import pathlib

import yaml

from setup.state import SetupState


logger = logging.getLogger(__name__)


async def phase_2_entity_config(state: SetupState) -> SetupState:
    yaml_path = pathlib.Path("aletheia-entities.yaml")
    
    config = None
    
    if yaml_path.exists():
        try:
            with open(yaml_path, "r", encoding="utf-8") as f:
                config = yaml.safe_load(f)
            logger.info("Loaded existing aletheia-entities.yaml")
        except Exception as e:
            logger.warning(f"Failed to load existing YAML: {e}")
            config = None
    
    if not config:
        config = await _generate_entity_config(state)
        
        with open(yaml_path, "w", encoding="utf-8") as f:
            yaml.dump(config, f, default_flow_style=False, sort_keys=False)
        logger.info(f"Wrote entity config to {yaml_path}")
    elif not config.get("services") or not config.get("projects"):
        if not config.get("services"):
            config["services"] = [
                {"name": "payment-service", "aliases": ["pay-svc", "payments"]},
            ]
        if not config.get("projects"):
            config["projects"] = [
                {"name": "Kafka", "aliases": ["kafka", "apache-kafka"]},
            ]
        if not config.get("scope_mappings"):
            channels, projects, repos = await _fetch_scopes_from_connectors()
            config["scope_mappings"] = await _cluster_scopes(channels, projects, repos)
        
        with open(yaml_path, "w", encoding="utf-8") as f:
            yaml.dump(config, f, default_flow_style=False, sort_keys=False)
        logger.info(f"Updated entity config at {yaml_path}")
    
    entity_config_done = bool(config.get("services") or config.get("projects"))
    
    return {
        **state,
        "yaml_path": str(yaml_path),
        "entity_config_done": entity_config_done,
        "phase": 2,
        "error": "" if entity_config_done else "Entity config incomplete",
    }


async def _generate_entity_config(state: SetupState) -> dict:
    config: dict = {
        "services": [],
        "projects": [],
        "scope_mappings": {},
    }
    
    interactive = os.environ.get("ALETHEIA_INTERACTIVE", "false").lower() == "true"
    
    if interactive:
        print("\n=== Phase 2: Entity Configuration ===")
        print("Enter canonical service names (comma-separated, or press Enter to skip):")
        services_input = input("> ").strip()
        if services_input:
            service_names = [s.strip() for s in services_input.split(",") if s.strip()]
            for name in service_names:
                aliases = await _suggest_aliases(name)
                config["services"].append({"name": name, "aliases": aliases})
        
        print("\nEnter canonical project names (comma-separated, or press Enter to skip):")
        projects_input = input("> ").strip()
        if projects_input:
            project_names = [p.strip() for p in projects_input.split(",") if p.strip()]
            for name in project_names:
                aliases = await _suggest_aliases(name)
                config["projects"].append({"name": name, "aliases": aliases})
    else:
        config["services"] = [
            {"name": "payment-service", "aliases": ["pay-svc", "payments"]},
        ]
        config["projects"] = [
            {"name": "Kafka", "aliases": ["kafka", "apache-kafka"]},
        ]
    
    channels, projects, repos = await _fetch_scopes_from_connectors()
    
    config["scope_mappings"] = await _cluster_scopes(channels, projects, repos)
    
    return config


async def _suggest_aliases(name: str) -> list[str]:
    try:
        from shared.llm_client import llm_complete

        prompt = f"""Suggest 3-5 short aliases or abbreviations for the following service or project name. Return only a JSON array of strings, nothing else.

Name: {name}

Aliases:"""

        model = os.environ.get("LLM_MODEL", "llama-3.1-8b-instant")

        text = await asyncio.to_thread(
            llm_complete,
            prompt,
            model=model,
            max_tokens=128,
            temperature=0.3,
            json_mode=True,
        )

        if not text:
            return []

        text = text.strip()
        if text.startswith("```"):
            text = text.split("\n", 1)[1].rsplit("```", 1)[0].strip()

        aliases = json.loads(text)
        if isinstance(aliases, list):
            return [a for a in aliases if isinstance(a, str)][:5]
        return []
    except Exception as e:
        logger.warning(f"Failed to get alias suggestions: {e}")
        return []


async def _fetch_scopes_from_connectors() -> tuple[list[str], list[str], list[str]]:
    from storage.postgres_client import get_postgres
    
    channels: list[str] = []
    projects: list[str] = []
    repos: list[str] = []
    
    pg = get_postgres()
    slack_token = pg.get_credential("slack", "token")
    if not slack_token:
        slack_token = os.environ.get("SLACK_TOKEN", "")
    
    if slack_token and os.environ.get("DEMO_MODE") != "true":
        try:
            import httpx
            async with httpx.AsyncClient() as client:
                resp = await client.get(
                    "https://slack.com/api/conversations.list",
                    headers={"Authorization": f"Bearer {slack_token}"},
                    params={"limit": 200, "types": "public_channel,private_channel"},
                    timeout=30,
                )
                data = resp.json()
                if data.get("ok"):
                    for ch in data.get("channels", []):
                        channels.append(ch["name"])
        except Exception as e:
            logger.warning(f"Failed to fetch Slack channels: {e}")
    
    if os.environ.get("DEMO_MODE") == "true":
        channels = ["incidents", "engineering", "payments", "general", "deployments"]
        projects = ["KAFKA", "INFRA"]
        repos = ["apache/kafka"]
    
    return channels, projects, repos


async def _cluster_scopes(channels: list[str], projects: list[str], repos: list[str]) -> dict:
    scope_mappings: dict = {}

    all_channels = channels or ["incidents", "engineering", "payments", "general", "deployments"]
    all_projects = projects or ["KAFKA"]
    all_repos = repos or ["apache/kafka"]

    try:
        from shared.llm_client import llm_complete

        scopes = {
            "slack_channels": [f"#{c}" for c in channels] if channels else [],
            "jira_projects": projects,
            "github_repos": repos,
        }

        prompt = f"""Given these Slack channels, Jira projects, and GitHub repos, cluster them into logical teams (e.g., engineering, hr, product). Output a JSON object where keys are team names and values match this structure: {{"slack_channels": [], "jira_projects": [], "github_repos": []}}. Only output JSON, nothing else.

Scopes to cluster:
{json.dumps(scopes, indent=2)}

Clustered mappings:"""

        model = os.environ.get("LLM_MODEL", "llama-3.1-8b-instant")

        text = await asyncio.to_thread(
            llm_complete,
            prompt,
            model=model,
            max_tokens=1024,
            temperature=0.3,
            json_mode=True,
        )

        if not text:
            raise ValueError("Empty LLM response")

        text = text.strip()
        if text.startswith("```"):
            text = text.split("\n", 1)[1].rsplit("```", 1)[0].strip()

        scope_mappings = json.loads(text)
        return scope_mappings
    except Exception as e:
        logger.warning(f"Failed to cluster scopes, falling back to default: {e}")
        scope_mappings["engineering"] = {
            "slack_channels": ["#incidents", "#engineering", "#deployments"],
            "jira_projects": all_projects,
            "github_repos": all_repos,
        }
        scope_mappings["default"] = {
            "slack_channels": ["#general"],
            "jira_projects": [],
            "github_repos": [],
        }
        return scope_mappings


if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description="Generate entity configuration")
    parser.add_argument("--interactive", action="store_true", help="Enable interactive prompts")
    args = parser.parse_args()
    
    if args.interactive:
        os.environ["ALETHEIA_INTERACTIVE"] = "true"
    
    asyncio.run(phase_2_entity_config({}))

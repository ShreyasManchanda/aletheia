import asyncio
import json
import os
from pathlib import Path

import requests


APACHE_JIRA_URL = "https://issues.apache.org/jira/rest/api/2"
GITHUB_API_URL = "https://api.github.com"


def capture_apache_jira(output_dir: Path) -> dict:
    output_file = output_dir / "jira_rest_issue.json"
    
    print("[jira] Fetching from Apache public Jira...")
    
    try:
        search_url = f"{APACHE_JIRA_URL}/search?jql=project=KAFKA&maxResults=5"
        response = requests.get(search_url, timeout=30)
        response.raise_for_status()
        
        data = response.json()
        
        issues = []
        for issue in data.get("issues", []):
            fields = issue.get("fields", {})
            issues.append({
                "key": issue.get("key"),
                "id": issue.get("id"),
                "self": issue.get("self"),
                "fields": {
                    "summary": fields.get("summary"),
                    "status": fields.get("status", {}).get("name") if fields.get("status") else None,
                    "priority": fields.get("priority", {}).get("name") if fields.get("priority") else None,
                    "issuetype": fields.get("issuetype", {}).get("name") if fields.get("issuetype") else None,
                    "created": fields.get("created"),
                    "updated": fields.get("updated"),
                    "creator": fields.get("creator", {}).get("displayName") if fields.get("creator") else None,
                    "assignee": fields.get("assignee", {}).get("displayName") if fields.get("assignee") else None,
                    "description": fields.get("description"),
                },
            })
        
        schema_data = {
            "source": "Apache Jira REST API",
            "url": APACHE_JIRA_URL,
            "project": "KAFKA",
            "total": data.get("total", 0),
            "issues": issues,
        }
        
        output_file.write_text(json.dumps(schema_data, indent=2))
        print(f"[jira] Captured {len(issues)} issues")
        return {"server": "jira", "success": True, "issues_count": len(issues)}
        
    except Exception as e:
        error_data = {"server": "jira", "error": str(e), "source": "Apache Jira REST API"}
        output_file.write_text(json.dumps(error_data, indent=2))
        print(f"[jira] Error: {e}")
        return {"server": "jira", "success": False, "error": str(e)}


def capture_github_pr(output_dir: Path, token: str) -> dict:
    output_file = output_dir / "github_rest_pr.json"
    
    print("[github] Fetching from GitHub REST API...")
    
    headers = {
        "Authorization": f"Bearer {token}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    
    try:
        owner = "modelcontextprotocol"
        repo = "servers"
        pr_url = f"{GITHUB_API_URL}/repos/{owner}/{repo}/pulls/1"
        
        response = requests.get(pr_url, headers=headers, timeout=30)
        response.raise_for_status()
        
        pr_data = response.json()
        
        simplified = {
            "source": "GitHub REST API",
            "url": pr_url,
            "pull_request": {
                "number": pr_data.get("number"),
                "title": pr_data.get("title"),
                "state": pr_data.get("state"),
                "user": pr_data.get("user", {}).get("login") if pr_data.get("user") else None,
                "body": pr_data.get("body"),
                "created_at": pr_data.get("created_at"),
                "updated_at": pr_data.get("updated_at"),
                "merged_at": pr_data.get("merged_at"),
                "closed_at": pr_data.get("closed_at"),
                "head": {
                    "ref": pr_data.get("head", {}).get("ref"),
                    "sha": pr_data.get("head", {}).get("sha"),
                },
                "base": {
                    "ref": pr_data.get("base", {}).get("ref"),
                    "sha": pr_data.get("base", {}).get("sha"),
                },
            },
        }
        
        output_file.write_text(json.dumps(simplified, indent=2))
        print(f"[github] Captured PR #{pr_data.get('number')}")
        return {"server": "github", "success": True}
        
    except Exception as e:
        error_data = {"server": "github", "error": str(e), "source": "GitHub REST API"}
        output_file.write_text(json.dumps(error_data, indent=2))
        print(f"[github] Error: {e}")
        return {"server": "github", "success": False, "error": str(e)}


def main():
    output_dir = Path(__file__).parent.parent / "data" / "schemas"
    output_dir.mkdir(parents=True, exist_ok=True)
    
    print("\n" + "=" * 60)
    print("Schema Capture")
    print("=" * 60 + "\n")
    
    print("Environment check:")
    github_token = os.environ.get("GITHUB_TOKEN")
    print(f"  GITHUB_TOKEN: {'set' if github_token else 'NOT SET'}")
    print()
    
    jira_result = capture_apache_jira(output_dir)
    
    if github_token:
        github_result = capture_github_pr(output_dir, github_token)
    else:
        error_data = {"server": "github", "error": "GITHUB_TOKEN not set"}
        (output_dir / "github_rest_pr.json").write_text(json.dumps(error_data, indent=2))
        print("[github] GITHUB_TOKEN not set, skipping")
        github_result = {"server": "github", "success": False, "error": "GITHUB_TOKEN not set"}
    
    print("\n" + "=" * 60)
    print("Results:")
    print("=" * 60)
    
    for r in [jira_result, github_result]:
        if isinstance(r, dict):
            name = r.get("server", "unknown")
            status = "OK" if r.get("success") else f"FAILED: {r.get('error', 'unknown')}"
            if "issues_count" in r:
                print(f"  [{name}] {status} ({r['issues_count']} issues)")
            else:
                print(f"  [{name}] {status}")
    print()


if __name__ == "__main__":
    main()

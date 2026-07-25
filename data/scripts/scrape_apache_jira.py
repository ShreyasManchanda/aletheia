#!/usr/bin/env python3
"""
Scrape Apache Kafka Jira tickets and save as JSON.

Usage:
    python data/scripts/scrape_apache_jira.py --project KAFKA --max 500 --output data/mock/jira/kafka_tickets.json
"""

import argparse
import json
import time

from dotenv import load_dotenv
load_dotenv()

import requests


APACHE_JIRA_URL = "https://issues.apache.org/jira/rest/api/2"


def scrape_jira(project: str, max_results: int = 500) -> list[dict]:
    issues = []
    start_at = 0
    batch_size = 100
    
    while len(issues) < max_results:
        jql = f"project={project} ORDER BY updated DESC"
        url = f"{APACHE_JIRA_URL}/search"
        params = {
            "jql": jql,
            "startAt": start_at,
            "maxResults": min(batch_size, max_results - len(issues)),
            "fields": "key,summary,description,status,priority,issuetype,created,updated,creator,assignee,comment",
        }
        
        print(f"Fetching {batch_size} issues starting at {start_at}...")
        
        try:
            response = requests.get(url, params=params, timeout=60)
            response.raise_for_status()
            data = response.json()
            
            batch = data.get("issues", [])
            if not batch:
                print("No more issues found")
                break
            
            issues.extend(batch)
            print(f"Fetched {len(batch)} issues, total: {len(issues)}")
            
            if len(batch) < batch_size:
                print("Reached end of results")
                break
            
            start_at += batch_size
            time.sleep(0.5)
        
        except requests.exceptions.RequestException as e:
            print(f"Error fetching issues: {e}")
            break
    
    return issues[:max_results]


def transform_issues(issues: list[dict]) -> list[dict]:
    transformed = []
    
    for issue in issues:
        key = issue.get("key", "")
        fields = issue.get("fields", {})
        
        summary = fields.get("summary", "")
        description = fields.get("description", "") or ""
        status = fields.get("status", {}).get("name", "")
        priority = fields.get("priority", {}).get("name", "")
        issuetype = fields.get("issuetype", {}).get("name", "")
        
        creator = fields.get("creator", {}) or {}
        author_email = creator.get("emailAddress", "unknown@apache.org")
        
        created = fields.get("created", "")
        updated = fields.get("updated", "")
        
        comments = []
        for c in fields.get("comment", {}).get("comments", []):
            author = c.get("author", {}).get("displayName", "unknown")
            body = c.get("body", "")
            created_date = c.get("created", "")
            comments.append({
                "author": author,
                "body": body,
                "created": created_date,
            })
        
        transformed.append({
            "key": key,
            "summary": summary,
            "description": description,
            "status": status,
            "priority": priority,
            "issuetype": issuetype,
            "creator": creator.get("displayName", "unknown"),
            "author_email": author_email,
            "created": created,
            "updated": updated,
            "comments": comments,
        })
    
    return transformed


def main():
    parser = argparse.ArgumentParser(description="Scrape Apache Kafka Jira tickets")
    parser.add_argument("--project", default="KAFKA", help="Jira project key")
    parser.add_argument("--max", type=int, default=500, help="Maximum number of issues to fetch")
    parser.add_argument("--output", default="data/mock/jira/kafka_tickets.json", help="Output file path")
    
    args = parser.parse_args()
    
    print(f"Scraping Jira project: {args.project}")
    print(f"Maximum issues: {args.max}")
    
    issues = scrape_jira(args.project, args.max)
    
    if not issues:
        print("No issues fetched")
        return
    
    transformed = transform_issues(issues)
    
    output_data = {
        "source": "Apache Jira REST API",
        "url": APACHE_JIRA_URL,
        "project": args.project,
        "total": len(transformed),
        "issues": transformed,
    }
    
    with open(args.output, "w", encoding="utf-8") as f:
        json.dump(output_data, f, indent=2, ensure_ascii=False)
    
    print(f"Saved {len(transformed)} issues to {args.output}")


if __name__ == "__main__":
    main()

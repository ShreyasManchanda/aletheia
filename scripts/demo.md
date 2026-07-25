# Aletheia Demo — Three-User Scenario

> Demonstrates permission-aware event reconstruction across Slack, Jira, and GitHub.

## Prerequisites

- Docker installed
- `.env` file configured (see `.env.example`)
- Docker containers running

## Step 1: Start Infrastructure

```bash
docker compose up -d
```

Wait for health checks to pass:
```bash
curl http://localhost:8000/health
```

## Step 2: Run Setup Wizard

```bash
python -m setup.wizard
```

This runs all 6 phases:
1. OAuth tokens stored
2. Entity configuration loaded
3. Users and permissions seeded
4. Bulk ingestion (Jira + GitHub + Slack)
5. Health check verification
6. Workers started

## Step 3: Generate Auth Tokens

```python
# Run in Python to generate tokens for each user
import jwt

JWT_SECRET = "your-jwt-secret"  # from .env

eng_token = jwt.encode({"sub": "engineering_user"}, JWT_SECRET, algorithm="HS256")
hr_token = jwt.encode({"sub": "hr_user"}, JWT_SECRET, algorithm="HS256")
admin_token = jwt.encode({"sub": "admin_user"}, JWT_SECRET, algorithm="HS256")

print(f"ENGINEERING: {eng_token}")
print(f"HR: {hr_token}")
print(f"ADMIN: {admin_token}")
```

## Step 4: Query as Engineer (Full Access)

```bash
curl -X POST http://localhost:8000/ask \
  -H "Authorization: Bearer <ENGINEERING_TOKEN>" \
  -H "Content-Type: application/json" \
  -d '{"query": "What happened with the share session errors?"}'
```

**Expected result**: Full event timeline with citations from Slack (incidents channel), Jira (KAFKA-20720), and GitHub. Chronological reconstruction with every participant cited.

## Step 5: Query as HR (Restricted Access)

```bash
curl -X POST http://localhost:8000/ask \
  -H "Authorization: Bearer <HR_TOKEN>" \
  -H "Content-Type: application/json" \
  -d '{"query": "What happened with the share session errors?"}'
```

**Expected result**: "No relevant documents found." — engineering event is architecturally unreachable. Not filtered after retrieval — never retrieved at all.

## Step 6: Query as Admin (Full Access)

```bash
curl -X POST http://localhost:8000/ask \
  -H "Authorization: Bearer <ADMIN_TOKEN>" \
  -H "Content-Type: application/json" \
  -d '{"query": "What happened with the share session errors?"}'
```

**Expected result**: Full event reconstruction plus cross-links to related events. Admin sees everything.

## Step 7: Multi-Turn Conversation

```bash
# First query
curl -X POST http://localhost:8000/ask \
  -H "Authorization: Bearer <ENGINEERING_TOKEN>" \
  -H "Content-Type: application/json" \
  -d '{"query": "What is KAFKA-20720 about?"}'
# Returns conversation_id in response

# Follow-up query
curl -X POST http://localhost:8000/ask \
  -H "Authorization: Bearer <ENGINEERING_TOKEN>" \
  -H "Content-Type: application/json" \
  -d '{"query": "What was the resolution?", "conversation_id": 1}'
```

## Verification

Run the cross-reference verification script:
```bash
python scripts/verify_demo_data.py
```

Expected output:
```
STATUS: ALL CHECKS PASSED
```

## Key Points to Highlight

1. **Same question, three different answers** — permissions inherited from Slack/Jira
2. **Deterministic linking** — every connection has a confidence score and structural reason
3. **Fully self-hosted** — data never leaves your infrastructure
4. **Retrospective reconstruction** — works on historical data, no incident declaration required
5. **Audit trail** — every answer cites its sources with clickable references

# Aletheia

> *Company knowledge, unconcealed.*

Aletheia is a self-hosted company knowledge assistant that automatically reconstructs events across Slack, Jira, and GitHub using deterministic cross-source linking and live permission mirroring.

Named after the Greek concept of truth as *unconcealment* — bringing hidden knowledge into the open.

[![Watch the demo](https://img.youtube.com/vi/QJISxrrbWz8/maxresdefault.jpg)]([(https://youtu.be/QJISxrrbWz8))]

## Quick Start

```bash
# 1. Clone the repository
git clone https://github.com/ShreyasManchanda/aletheia.git
cd aletheia

# 2. Configure environment
cp .env.example .env
# Edit .env with your keys: GEMINI_API_KEY, JWT_SECRET, COMPANY_LLM_API_KEY, etc.
pip install -r requirements.txt

# 3. Start infrastructure
docker compose up -d qdrant neo4j redis postgres

# 4. Run API + setup
uvicorn api.main:app --reload --port 8000
# In another terminal:
python -m setup.wizard

# 5. Run the React UI (optional)
cd frontend && cp .env.example .env && npm install && npm run dev

# 6. Health check
curl http://localhost:8000/health
```

## Architecture

Aletheia connects to three data sources (Slack, Jira, GitHub), normalizes them into a unified schema, stores embeddings in Qdrant, builds a relationship graph in Neo4j, and retrieves answers using a hybrid GraphRAG pipeline with RBAC enforcement.

See [docs/architecture.md](docs/architecture.md) for the full data flow diagram.

## Key Design Decisions

- **RBAC is Postgres-driven.** User permissions are fetched from Postgres at query time, not stored in Qdrant. Permission changes take effect immediately.
- **Entity normalization is a single shared function.** Lives in `shared/normalize.py`. Used identically at ingest time and query time.
- **Graph traversal has a degree cap of 50 edges per hop.** Prevents supernode OOM on high-volume channels.
- **NormalizedChunk is the only schema between ingestion and storage.** 19 fields, immutable interface.
- **Webhooks fail closed.** Unsigned webhooks are rejected unless `DEMO_MODE` or `ALLOW_INSECURE_WEBHOOKS` is set. Production must configure provider secrets.

## Demo Scenario

Three-user query demonstrating permission-aware retrieval:

| User | Query | Result |
|------|-------|--------|
| Engineer | "What happened with the share session errors?" | Full event timeline with Slack, Jira, GitHub citations |
| HR | "What happened with the share session errors?" | "No results found" — architecturally unreachable |
| Admin | "What happened with the share session errors?" | Full event + cross-linked related events |

See [scripts/demo.md](scripts/demo.md) for the complete reproduction guide.

## Evaluation

RAGAS evaluation scores (reference-free):

| Date | Corpus Size | Context Relevance | Faithfulness | Answer Relevance | Change |
|------|------------|------------------|-------------|----------------|--------|
| 2026-06-26 | 144 | 0.20 | 0.62 | 0.77 | Baseline (Gemini generation, reranker scores, cosine similarity) |
| 2026-06-26 | 134 | 0.207 | 0.692 | 0.789 | Re-ingested with full text field in Qdrant payload |
| 2026-06-28 | 109 | 0.7525 | 0.7932 | 0.8086 | 1500-char context, temp 0.3, Porter stemmer, 10 sources, tuned system prompt (conditional citations, grounding emphasis, inline citations)

Run evaluation:
```bash
python -m evaluation.run_ragas --questions 25
```

## Environment Variables

| Variable | Required | Default | Description |
|----------|----------|---------|-------------|
| `DATABASE_URL` | No | `postgresql://aletheia:aletheia@localhost:5432/aletheia` | Postgres connection string |
| `QDRANT_URL` | No | `http://localhost:6333` | Qdrant connection URL |
| `NEO4J_URL` | No | `bolt://localhost:7687` | Neo4j bolt URL |
| `NEO4J_PASSWORD` | No | — | Neo4j auth password |
| `REDIS_URL` | No | `redis://localhost:6379` | Redis connection URL |
| `JWT_SECRET` | Yes | — | Secret key for JWT signing (must match frontend `VITE_JWT_SECRET` in demo) |
| `GEMINI_API_KEY` | No | — | Gemini key for classification, Pass 2 linking, and generation fallback |
| `COMPANY_LLM_API_KEY` | No | — | Company LLM key for answer generation |
| `OPENAI_API_KEY` / `LLM_API_KEY` | No | — | OpenAI-compatible alternatives for generation |
| `DEMO_MODE` | No | `false` | Demo mode (local Slack JSON, unsigned webhooks allowed) |
| `ALLOW_INSECURE_WEBHOOKS` | No | `0` | Accept unsigned webhooks when secrets are unset (local only) |
| `GITHUB_WEBHOOK_SECRET` | Prod | — | GitHub webhook HMAC secret |
| `SLACK_SIGNING_SECRET` | Prod | — | Slack request signing secret |
| `JIRA_WEBHOOK_SECRET` | Prod | — | Jira shared webhook secret |
| `SKIP_VERIFICATION` | No | `false` | Skip Phase 5 verification during setup |

Full template: [`.env.example`](.env.example). Frontend vars: [`frontend/.env.example`](frontend/.env.example).

## Project Structure

```
aletheia/
├── ingestion/      ← NormalizedChunk production, entity extraction, linking
├── storage/        ← Qdrant, Neo4j, Postgres client wrappers
├── shared/         ← BGE embedder, entity normalization, patterns
├── retrieval/      ← RAG pipeline: classifier → RBAC → search → graph → rerank
├── events/         ← Event node detection and timeline reconstruction
├── api/            ← FastAPI routes, JWT auth, generation
├── worker/         ← ingestion_worker and linking_worker
├── setup/          ← LangGraph 6-phase setup graph
├── frontend/       ← React chat UI (Vite + Vitest)
├── evaluation/     ← RAGAS evaluation runner
├── tests/          ← Test suites
├── data/           ← Mock data and generation scripts
└── scripts/        ← Utility scripts
```

## Development

```bash
# Backend tests
pytest tests/ -v
pytest tests/test_rbac.py -v

# Frontend
cd frontend
npm install
npm run dev        # http://localhost:5173
npm run typecheck
npm test

# Evaluation
python -m evaluation.run_ragas

# Verify demo data
python scripts/verify_demo_data.py
```

## License

MIT

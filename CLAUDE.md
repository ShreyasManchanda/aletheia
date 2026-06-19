# Aletheia — Claude Code Instructions

@AGENTS.md
Read AGENTS.md before starting any task. It contains the full project context, invariants, and approval gates.

---

## Commands

```bash
# Start full stack
docker compose up

# FastAPI dev server
uvicorn api.main:app --reload --port 8000

# Workers
python -m worker.ingestion_worker
python -m worker.linking_worker

# Tests
pytest tests/
pytest tests/test_rbac.py -v

# RAGAS evaluation
python evaluation/run_ragas.py

# Dependencies
pip install -r requirements.txt

# Pre-commit hook (runs automatically)
# See .githooks/pre-commit for the checks enforced
```

---

## Before Running Any Bash Command

State what the command does and why before running it. For destructive operations (dropping tables, clearing Qdrant collections, deleting Neo4j nodes), always ask before executing.

Never run a command that modifies production data or clears ingestion state without explicit confirmation.

---

## Agentic Task Behaviour

For long autonomous tasks, check in at natural breakpoints — after completing each logical unit, not after every file. A natural breakpoint is: a module is complete and its tests pass, or a phase boundary is reached.

If a task requires more than 10 file edits, pause before starting and list the full set of changes planned. Get confirmation before proceeding.

If you hit something unexpected mid-task (a contract mismatch, an undocumented edge case, a schema conflict), stop and surface it rather than working around it silently.

After completing any task, update IMPLEMENTATION.md — check off the completed item and update Current Phase and Next Task at the top.

---

## Before Writing Any Code

If the target folder has a CONTEXT.md, read it first. State which CONTEXT.md you read and what constraint it imposed on your implementation before writing any code.


---

## Security Rules

Never add an external API call not already documented in SPEC.md as approved. Approved: Gemini Flash in retrieval/ (classifier), worker/ (Pass 2 linking),
events/ (event titles). Company LLM key in api/ (generation). Everything else requires explicit approval — these modules handle company data. These modules run on company data. Any outbound call is a data privacy concern.

Never change the order of steps in the retrieval pipeline (retrieval/hybrid_search.py or any orchestration file). The RBAC gate must always be first.

---

## What This File Is

Working memory for Claude Code sessions. Not documentation. When a session surfaces a pattern, bug, or rule that would help future sessions, propose an update. Keep under 200 lines. Point to files, never paste code blocks.

## Task Completion Protocol

After completing any unit of work:
1. Check off the completed item in IMPLEMENTATION.md
2. Update "Current Phase" and "Next Task" at the top of IMPLEMENTATION.md
3. If a bug was encountered during the work, add an entry to BUGS.md
4. If a decision was made that deviates from SPEC.md, add it to the Decisions Log in IMPLEMENTATION.md
5. Optionally run `pwsh scripts/complete-task.ps1` to automate steps 1-4

Do not consider a task complete until IMPLEMENTATION.md reflects the completion. A pre-commit hook at `.githooks/pre-commit` enforces these checks on every commit.

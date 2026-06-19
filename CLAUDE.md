# Aletheia — Claude Code Instructions

@AGENTS.md
Read AGENTS.md before starting any task. It contains the full project context, invariants, and approval gates.

---

## Before Running Any Bash Command

State what the command does and why before running it. For destructive operations (dropping tables, clearing Qdrant collections, deleting Neo4j nodes), always ask before executing.

Never run a command that modifies production data or clears ingestion state without explicit confirmation.

---

## Agentic Task Behaviour

For long autonomous tasks, check in at natural breakpoints — after completing each logical unit, not after every file. A natural breakpoint is: a module is complete and its tests pass, or a phase boundary is reached.

If a task requires more than 10 file edits, pause before starting and list the full set of changes planned. Get confirmation before proceeding.

If you hit something unexpected mid-task (a contract mismatch, an undocumented edge case, a schema conflict), stop and surface it rather than working around it silently.

---

## Before Writing Any Code

If the target folder has a CONTEXT.md, read it first. State which CONTEXT.md you read and what constraint it imposed on your implementation before writing any code.

---

## What This File Is

Working memory for Claude Code sessions. Not documentation. When a session surfaces a pattern, bug, or rule that would help future sessions, propose an update. Keep under 200 lines. Point to files, never paste code blocks.

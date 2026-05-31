# AGENTS.md

## Repo Purpose

`ai-assist-poc` owns a local proof of concept for the AI Assist Google Docs and
OpenAI product loop. It is intentionally scrappy and local-only: localhost
Google OAuth, real Google Docs read/write, real OpenAI structured proposals,
in-memory proposed actions, and a rough frontend.

## Agent Instructions

- Read `README.md`, `../AGENTS.md`, `../ai-assist-platform-context.md`, and
  `../ai-assist-architecture/implementation-task-breakdown.md` before changing
  behavior.
- Keep this repo separate from production service implementation. Do not move
  AWS, CDK, KMS, DynamoDB, production auth, durable secret storage, or deployment
  pipeline work into this POC unless the parent/user explicitly asks.
- Keep local secrets only in ignored `.env` files. Do not commit provider keys,
  OAuth tokens, bearer tokens, Google refresh tokens, raw prompts, document
  text, model responses, or action payload plaintext.
- Preserve the POC safety gate: proposed actions require user approval before
  apply, and apply must re-read the Google Doc and verify the original target
  text before mutation.
- Keep MVP write-back limited to `REPLACE_TEXT` unless the parent/user approves
  adding another mutation type.
- Prefer small local adapters and tests over production-grade abstractions.
- Keep `.venv/`, `node_modules/`, `dist/`, build metadata, coverage output,
  and `.env` files ignored and untracked.

## Commands

Backend:

- Install with `cd backend && python3 -m venv .venv && . .venv/bin/activate && python -m pip install -e ".[dev]"`.
- Run with `cd backend && . .venv/bin/activate && uvicorn ai_assist_poc.app:app --reload --host 127.0.0.1 --port 8787`.
- Test with `cd backend && .venv/bin/python -m unittest discover -s tests`.
- Compile-check with `cd backend && .venv/bin/python -m compileall ai_assist_poc`.

Frontend:

- Install with `cd frontend && npm install`.
- Run with `cd frontend && npm run dev`.
- Build-check with `cd frontend && npm run build`.

## Review Notes

Before committing, review for tracked local secrets, raw document/model content
logging, unsafe Google Docs writes, missing approval gates, stale-target
handling, and ignored generated artifacts.

## Commit Messages

All commits in this repo must use this format:

```text
docs/feat/fix/(or another appropriate type): title of change

problem: <description of problem>
solution: <description of solution>
impact: <impact of this change>
reference: <reference to this change in the docs if applicable>
```

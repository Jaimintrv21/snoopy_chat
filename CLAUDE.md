# Snoopy Chat

Offline-first local AI chat application for home use.

## Project Structure
- `backend/` — Python 3.11, FastAPI, Pydantic v2, Uvicorn
- `frontend/` — React 19, TypeScript, Vite, Tailwind CSS, Zustand, TanStack Query
- `models/chat/` and `models/coding/` — GGUF model files
- `scripts/` — Utility scripts
- `data/` — MongoDB and Neo4j data directories
- `logs/` — Structured JSONL logs
- `runtime/` — paths.json, secrets.env, secret_key

## Commands
- Start: `start.bat` (double-click or run from terminal)
- Stop: `stop.bat`
- Dev frontend: `cd frontend && npm run dev`
- Dev backend: `python -m uvicorn backend.app.main:app --reload --port 8000`
- Reset admin password: `python scripts/reset_admin_password.py`

## Key Design Decisions
- Hexagonal architecture: domain code has no framework imports
- MongoDB via PyMongo AsyncMongoClient (not Motor)
- Ollama on port 11435 (not default 11434) with OLLAMA_NO_CLOUD=1
- All assets bundled locally, CSP self-only, no CDN links
- Brand kit: Fraunces (headings), Plus Jakarta Sans (body), JetBrains Mono (code)
- Dark theme default, light switch per user
- Universal hardware scaling: auto-detects CPU/RAM/GPU and recommends models

## Current Phase
Phase 1 + 2 + 3 + 4 + 5 + 6 + 7 + 8 — Foundation, accounts, chat UI, code agent, memory system with Neo4j graph, chat summaries, hybrid retrieval, plugins with skill upload, slash commands, backup/restore, admin panel with overview, users, audit log, log viewer, analytics, and warnings, and PC connector with check-in listener, pairing, model routing, failover, and admin page.

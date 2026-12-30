# Snoopy Chat

A local AI chat application built for home use. Runs entirely on your own hardware with no internet required after setup. Your conversations, your data, your machine.

---

## What It Does

Snoopy Chat gives you a full-featured AI assistant that runs offline on your PC:

- **Chat** with local AI models (no data leaves your machine)
- **Code Agent** that can read, edit, and test code in a plan-edit-test workflow
- **Memory** that remembers facts across conversations using a knowledge graph
- **Plugins** via `.skill` files that add slash commands (`/research`, `/code`, `/humanizer`, etc.)
- **Multi-PC support** to offload AI work to other computers on your network
- **Admin panel** with user management, analytics, audit logs, and system monitoring
- **Multiple users** with separate accounts, isolated data, and role-based access

---

## Requirements

| Component | Minimum | Recommended |
|-----------|---------|-------------|
| **OS** | Windows 10 64-bit | Windows 11 |
| **RAM** | 8 GB | 16+ GB |
| **Storage** | 20 GB free | 40+ GB free |
| **GPU** | Not required | NVIDIA or AMD for faster AI |
| **Internet** | Only for initial download | Not needed after setup |

Everything else (Python, Node.js, MongoDB, Neo4j, Ollama) is downloaded and bundled automatically.

---

## Quick Start

### Same PC (has internet)

If you're setting up on a PC that has internet access:

```
1. download.bat        ← Downloads everything (~20-40 GB)
2. install.bat         ← Installs and configures
3. start.bat           ← Starts all services
4. first_time_setup.bat ← Creates admin account (run once)
5. Open http://127.0.0.1:8000
```

### Offline PC (no internet)

If the target PC has no internet, use any PC with internet to download first:

```
Internet PC                          Offline PC
───────────                          ──────────
1. download.bat
2. Copy the entire folder ──────►  3. install.bat
   (USB drive, network share,      4. start.bat
    or any other method)           5. first_time_setup.bat
                                   6. Open http://127.0.0.1:8000
```

---

## Setup Guide

### Step 1: Download

> Run on a PC with internet. Skip if setting up on the same PC.

Double-click **`download.bat`** or run it from a terminal.

This downloads everything the app needs into a `bundle/` folder:

| What | Why |
|------|-----|
| Python 3.12 | Backend runtime |
| Node.js 24 | Frontend build tools |
| MongoDB 8.0 | Chat and user data storage |
| Neo4j + Java 21 | Memory knowledge graph |
| Ollama | AI model runtime |
| All pip packages | Backend dependencies (FastAPI, PyMongo, etc.) |
| All npm packages | Frontend dependencies (React, Vite, Tailwind, etc.) |
| AI models | Chat, coding, and embedding models |
| ripgrep | Fast code search for the code agent |
| llama.cpp | Alternative model runtime |

**To change which AI models are downloaded**, edit the top of `download.bat`:

```powershell
$Models = @('qwen3.5:9b', 'mimo-v2.6:9b', 'nomic-embed-text')
```

The script is safe to run again: finished downloads are skipped, interrupted ones resume.

When it says **ALL DONE**, the folder is ready to copy.

### Step 2: Install

> Run on the target PC (the one that will run Snoopy Chat).

Double-click **`install.bat`**.

This extracts and configures everything from the `bundle/` folder:

1. Verifies all downloaded files against checksums
2. Installs Visual C++ runtime (if needed)
3. Creates a Python virtual environment and installs packages
4. Extracts MongoDB, Neo4j, Ollama, Node.js, and other tools
5. Builds the frontend
6. Generates a Neo4j password
7. Writes tool paths to `runtime/paths.json`

When it says **INSTALL COMPLETE**, you're ready to start.

**Optional**: If you prefer conda over a virtual environment, run `create_env.bat` *before* `install.bat`.

### Step 3: Start

Double-click **`start.bat`**.

This starts all services in order:

| Service | Port | Purpose |
|---------|------|---------|
| MongoDB | 27017 | Data storage |
| Neo4j | 7687 | Memory graph |
| Ollama | 11435 | AI model runtime |
| Backend | 8000 | API + serves the frontend |
| Check-in Listener | 8765 | Receives worker node heartbeats |

The script waits for each service to be ready before moving to the next. Keep this window open — it runs the backend server in the foreground.

### Step 4: First-Time Setup

> Run once, while `start.bat` is running in another window.

Double-click **`first_time_setup.bat`**.

This:
1. Verifies MongoDB, Neo4j, and Ollama are connected
2. Creates your **admin account** (you pick the username and password)
3. Seeds the default plugins (11 skill files from `C:\SKILLS-AI`, if present)

After this, open **http://127.0.0.1:8000** in your browser and sign in.

### Step 5: Stop

Double-click **`stop.bat`** to shut everything down.

This stops: Backend (port 8000), Ollama (port 11435), Neo4j (port 7687), MongoDB (port 27017).

---

## Adding Worker PCs

You can add other PCs on your network to share their GPU for AI processing.

### On the main PC

1. Open the **Admin Panel** > **Connector** tab
2. Note the **pairing code** shown there

### On the worker PC

1. Copy the Snoopy Chat folder to the worker PC
2. Run `install.bat` (only Ollama and Python are needed, but the full install is fine)
3. Pull AI models on the worker: `ollama pull qwen3.5:9b`
4. Run:

```
server.bat <main-pc-ip> <pairing-code> "Worker Name"
```

For example:

```
server.bat 192.168.1.100 abc123 "Living Room PC"
```

### Back on the main PC

1. The worker PC appears in the Connector tab as "Pending"
2. Click **Approve** to allow it
3. The worker's models are now available for routing

The worker sends a heartbeat every 10 seconds. If the main PC can't reach the worker, it automatically fails over to another available PC (or uses its own GPU).

| Worker setting | What it does |
|----------------|--------------|
| **Drain** | Finish current requests, take no new ones |
| **Disable** | Stop routing to this worker |
| **Revoke** | Remove the worker's authentication token |

---

## Project Structure

```
snoopy_chat system/
  backend/              Python backend (FastAPI/Starlette)
    app/
      adapters/          Database, auth, model, memory adapters
      api/routes/        API endpoints
      connector/         PC connector (check-in, routing)
      domain/            Domain models and interfaces
      skills/            Skill file validator
      agent/             Code agent loop
  frontend/             React frontend (TypeScript, Vite, Tailwind)
    src/
      features/          Chat, plugins, memory, admin, profile, etc.
      components/        Shared UI components
      theme/             CSS tokens, global styles
    public/
      fonts/             Fraunces, Plus Jakarta Sans, JetBrains Mono
      icons/             SVG icons and app icons
      images/            Logo variations
  scripts/              Utility scripts
    first_time_setup.py  First-run configuration
    worker_heartbeat.py  Worker node heartbeat client
    reset_admin_password.py  Password reset tool
    seed_skills.py       Bulk skill importer
  runtime/              Generated at install time
    paths.json           Paths to all installed tools
    secrets.env          Neo4j password
    secret_key           Session signing key
  data/                 Database files
    mongo/               MongoDB data
    neo4j/               Neo4j data
    backups/             Backup archives
  models/
    chat/                GGUF chat model files (for llama.cpp)
    coding/              GGUF coding model files
  bundle/               Downloaded installers and packages
  logs/                 JSONL structured logs
  download.bat          Step 1: Download everything (internet PC)
  create_env.bat        Optional: Create conda environment
  install.bat           Step 2: Install from bundle (offline PC)
  start.bat             Step 3: Start all services
  first_time_setup.bat  Step 4: Create admin, seed skills (once)
  server.bat            Worker node: connect to main PC
  stop.bat              Stop all services
```

---

## Using the App

### Chat Modes

The chat composer has a dropdown with three modes:

| Mode | What it does |
|------|--------------|
| **Chat** | General conversation with the AI |
| **Code** | Coding-focused mode with syntax highlighting |
| **Agent Alpha** | Full code agent with file read/write, diff approval, and testing |

**Shift+Enter** creates a new line. **Enter** sends the message.

### Slash Commands

Type `/` in the chat input to see available plugins. Each plugin adds a slash command:

| Command | What it does |
|---------|--------------|
| `/code` | Master coding assistant |
| `/research` | Deep research and academic writing |
| `/prompting` | Prompt engineering guidance |
| `/humanizer` | Removes AI-sounding writing |
| `/impeccable` | Frontend design critique and redesign |
| `/ponytail` | Lazy senior dev mode (simplest solution) |
| `/caveman` | Terse caveman voice |
| `/superpowers` | Disciplined software dev workflow |
| `/resumeskill` | Resume/CV creation and optimization |
| `/master-research` | ML paper quality research |
| `/master-prompting` | Advanced prompt + loop design |

Upload your own `.skill` files in the **Plugins** section to add more.

### Memory

Snoopy Chat remembers facts from your conversations:

- Facts are extracted automatically in the background
- Related entities are linked in a knowledge graph
- Previous context is retrieved when relevant to new conversations
- Each user's memory is isolated — no cross-user leakage
- Export and import memory between installations

### Admin Panel

Accessible to admin users from the sidebar:

| Tab | What it shows |
|-----|---------------|
| **Overview** | User count, online now, activity trends |
| **Users** | Manage accounts, roles, passwords, permissions |
| **Audit** | Every admin action logged and filterable |
| **Logs** | Real-time structured logs with level/component filters |
| **Analytics** | Token usage, response times, user flow, model stats |

---

## Configuration

### Ports

| Service | Port | Set by |
|---------|------|--------|
| Backend | 8000 | `start.bat` uvicorn command |
| Ollama (main) | 11435 | `OLLAMA_HOST` env var in `start.bat` |
| Ollama (worker) | 11436 | `OLLAMA_PORT` in `server.bat` |
| MongoDB | 27017 | `start.bat` mongod command |
| Neo4j Bolt | 7687 | Neo4j default |
| Neo4j HTTP | 7474 | Neo4j default |
| Check-in Listener | 8765 | `config.py` `connector_port` |

### Environment Variables

| Variable | Default | Purpose |
|----------|---------|---------|
| `OLLAMA_HOST` | `127.0.0.1:11435` | Ollama API address |
| `OLLAMA_NO_CLOUD` | `1` | Prevents Ollama from phoning home |
| `OLLAMA_MAX_LOADED_MODELS` | `2` | Max models in GPU memory |
| `SKILLS_DIR` | `C:\SKILLS-AI` | Directory for default `.skill` files |

### AI Models

The default setup downloads three models:

| Model | Size | Purpose |
|-------|------|---------|
| `qwen3.5:9b` | ~6 GB | Chat conversations |
| `mimo-v2.6:9b` | ~6 GB | Code generation |
| `nomic-embed-text` | ~300 MB | Text embeddings for memory |

To add more models after installation, start Ollama and pull:

```
set OLLAMA_HOST=127.0.0.1:11435
ollama pull <model-name>
```

Or place GGUF files in `models/chat/` or `models/coding/` for use with llama.cpp.

---

## Troubleshooting

### "MongoDB did not start"

- Check `logs/mongod.log` for errors
- Make sure port 27017 is not already in use: `netstat -ano | findstr :27017`
- Verify the `data/mongo/` directory exists and is writable

### "Neo4j did not start"

- Check `logs/neo4j.log` for errors
- Make sure Java is installed (install.bat handles this)
- Verify `JAVA_HOME` is set correctly in `runtime/paths.json`

### "Ollama did not start"

- Make sure port 11435 is not already in use
- Check if another Ollama instance is running on the default port (11434)
- Try starting Ollama manually: `set OLLAMA_HOST=127.0.0.1:11435 && ollama serve`

### "No models available"

- Check Ollama is running: `curl http://127.0.0.1:11435/api/tags`
- Pull a model: `set OLLAMA_HOST=127.0.0.1:11435 && ollama pull qwen3.5:9b`
- For GGUF models, place them in `models/chat/` or `models/coding/`

### "Cannot sign in" / Lost admin password

Run from the project root:

```
python scripts/reset_admin_password.py
```

### Worker PC won't connect

- Verify both PCs are on the same network
- Check the main PC's firewall allows port 8765
- Make sure the pairing code hasn't expired (regenerate from admin panel)
- Check that Ollama is running on the worker: `curl http://127.0.0.1:11436/api/tags`

### Frontend not loading

- Check that the frontend was built: look for `frontend/dist/index.html`
- If missing, build it: `cd frontend && npm run build`
- Clear browser cache and reload

---

## Security

- All traffic stays on `127.0.0.1` by default (not exposed to the network)
- Passwords are hashed with argon2id (time=3, memory=64MB, parallelism=4)
- Sessions use HttpOnly, SameSite=Strict cookies
- CSRF protection on all state-changing requests
- Content Security Policy: `default-src 'self'` (no external resources loaded)
- Worker PCs must pair with a code and be approved by an admin
- Neo4j password is auto-generated and stored in `runtime/secrets.env`
- Each user's data is isolated (chats, memory, activity)
- No telemetry, no analytics, no external API calls at runtime

---

## Development

### Frontend dev server

```
cd frontend
npm run dev
```

Runs on `http://localhost:5173` with hot reload. API requests proxy to `http://127.0.0.1:8000`.

### Backend dev server

```
python -m uvicorn backend.app.main:app --reload --port 8000
```

### Type checking

```
cd frontend
npx tsc --noEmit
```

### Running tests

```
cd frontend
npm test
```

---

## Tech Stack

| Layer | Technology |
|-------|------------|
| **Frontend** | React 19, TypeScript, Vite, Tailwind CSS, Zustand, TanStack Query |
| **Backend** | Python 3.12, Starlette, Pydantic v2, Uvicorn |
| **Database** | MongoDB 8.0 (documents), Neo4j (knowledge graph) |
| **AI Runtime** | Ollama, llama.cpp |
| **Auth** | argon2id hashing, HttpOnly cookies, CSRF tokens |
| **Fonts** | Fraunces (headings), Plus Jakarta Sans (body), JetBrains Mono (code) |
| **Architecture** | Hexagonal — domain code has no framework imports |

---

## API Reference

All endpoints require authentication (session cookie) unless noted.

<details>
<summary><strong>Auth</strong> — Sign up, sign in, profile</summary>

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/auth/signup` | Create account |
| POST | `/api/auth/login` | Sign in |
| POST | `/api/auth/logout` | Sign out |
| GET | `/api/auth/me` | Current user info |
| PUT | `/api/auth/profile` | Update profile |
| POST | `/api/auth/password` | Change password |
| PUT | `/api/auth/settings` | Update user settings |

</details>

<details>
<summary><strong>Chat</strong> — Conversations and messages</summary>

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/chats` | List chats |
| POST | `/api/chats` | Create chat |
| GET | `/api/chats/{id}` | Get chat |
| PUT | `/api/chats/{id}` | Update chat |
| DELETE | `/api/chats/{id}` | Delete chat |
| GET | `/api/chats/{id}/messages` | Get messages |
| POST | `/api/chats/{id}/messages` | Send message (SSE stream) |

</details>

<details>
<summary><strong>Models</strong> — AI model management</summary>

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/models` | List available models |
| GET | `/api/models/status` | Model load status |
| POST | `/api/models/preload` | Preload a model |

</details>

<details>
<summary><strong>Plugins</strong> — Skill management</summary>

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/skills` | List installed skills |
| POST | `/api/skills` | Upload a skill file |
| POST | `/api/skills/seed` | Seed default skills (admin) |
| GET | `/api/skills/autocomplete` | Slash command suggestions |
| POST | `/api/skills/command` | Execute slash command |
| PUT | `/api/skills/{id}` | Enable/disable skill |
| DELETE | `/api/skills/{id}` | Delete skill |

</details>

<details>
<summary><strong>Memory</strong> — Knowledge graph</summary>

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/memory` | List memories |
| GET | `/api/memory/search` | Search memories |
| GET | `/api/memory/context` | Get context for a prompt |
| POST | `/api/memory/export` | Export memories |
| POST | `/api/memory/import` | Import memories |
| DELETE | `/api/memory/{id}` | Delete a memory |

</details>

<details>
<summary><strong>Agent</strong> — Code agent tasks</summary>

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/agent/task` | Start agent task |
| GET | `/api/agent/task/{id}` | Get task status |
| GET | `/api/agent/task/{id}/stream` | Stream task events (SSE) |
| GET | `/api/agent/tasks` | List tasks |
| POST | `/api/agent/task/{id}/approve` | Approve a step |
| POST | `/api/agent/task/{id}/reject` | Reject a step |
| POST | `/api/agent/task/{id}/cancel` | Cancel task |
| POST | `/api/agent/task/{id}/undo` | Undo last change |

</details>

<details>
<summary><strong>Workspace</strong> — File operations</summary>

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/workspace/tree` | Directory listing |
| GET | `/api/workspace/file` | Read file |
| POST | `/api/workspace/file` | Write file |
| POST | `/api/workspace/search` | Search text in files |
| POST | `/api/workspace/symbols` | Find code symbols |
| GET | `/api/workspace/git/status` | Git status |
| GET | `/api/workspace/git/diff` | Git diff |
| GET | `/api/workspace/git/log` | Git log |
| POST | `/api/workspace/command` | Run shell command |

</details>

<details>
<summary><strong>Connector</strong> — Worker PC management (admin)</summary>

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/connector/pcs` | List connected PCs |
| POST | `/api/connector/pcs` | Add a PC manually |
| PUT | `/api/connector/pcs/{id}` | Update PC settings |
| POST | `/api/connector/pcs/{id}/approve` | Approve PC |
| POST | `/api/connector/pcs/{id}/reject` | Reject PC |
| POST | `/api/connector/pcs/{id}/enable` | Enable PC |
| POST | `/api/connector/pcs/{id}/disable` | Disable PC |
| POST | `/api/connector/pcs/{id}/drain` | Drain PC |
| POST | `/api/connector/pcs/{id}/undrain` | Undrain PC |
| POST | `/api/connector/pcs/{id}/revoke` | Revoke token |
| DELETE | `/api/connector/pcs/{id}` | Remove PC |
| POST | `/api/connector/pcs/{id}/test` | Speed test |
| GET | `/api/connector/pcs/{id}/events` | PC event log |
| GET | `/api/connector/pairing` | Pairing code info |
| POST | `/api/connector/pairing/regenerate` | New pairing code |
| GET | `/api/connector/router/status` | Router slot status |

</details>

<details>
<summary><strong>Admin</strong> — System management (admin)</summary>

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/admin/overview` | Dashboard stats |
| GET | `/api/admin/users` | User list |
| POST | `/api/admin/users` | Create user |
| PUT | `/api/admin/users/{id}` | Update user |
| DELETE | `/api/admin/users/{id}` | Delete user |
| GET | `/api/admin/users/{id}/activity` | User activity |
| POST | `/api/admin/users/{id}/reset-password` | Reset password |
| GET | `/api/admin/settings` | App settings |
| PUT | `/api/admin/settings` | Update settings |
| GET | `/api/admin/audit` | Audit log |
| GET | `/api/admin/audit/export` | Export audit CSV |
| GET | `/api/admin/backup` | Create backup |
| POST | `/api/admin/backup/restore` | Restore backup |
| GET | `/api/admin/backup/status` | Backup status |
| GET | `/api/admin/analytics` | Analytics overview |

</details>

---

## All Scripts Reference

| Script | When to run | What it does |
|--------|-------------|--------------|
| `download.bat` | Once, on internet PC | Downloads all dependencies into `bundle/` |
| `create_env.bat` | Optional, before install | Creates a conda environment (alternative to venv) |
| `install.bat` | Once, on target PC | Installs everything from the bundle |
| `start.bat` | Every time you use the app | Starts MongoDB, Neo4j, Ollama, and the backend |
| `first_time_setup.bat` | Once, after first start | Creates admin account, seeds skills |
| `server.bat` | On worker PCs | Connects a secondary PC's GPU to the main PC |
| `stop.bat` | When done | Stops all services |
| `scripts/reset_admin_password.py` | If you forget the password | Resets admin password from command line |
| `scripts/seed_skills.py` | To reload skills | Re-imports `.skill` files from `C:\SKILLS-AI` |

---

## License

For personal and home use.

# Snoopy Chat Progress

## Phase 1: Foundation and Offline Skeleton
- [x] Environment report
- [x] Layout, config, verify-phase skill
- [x] start.bat and stop.bat
- [x] Interfaces defined; model adapters stream a reply
- [x] Chat and coding model discovery from both sources (Ollama + GGUF)
- [x] Theme tokens with brand kit palette, dark default, light switch
- [x] Structured logging with JSONL, request IDs, redaction
- [ ] CSP and external-URL test (needs runtime test)
- [ ] Gate: streamed local reply with internet off (needs MongoDB + running model)

## Phase 2: Accounts, Roles, and Settings
- [x] Sign up, sign in, sign out pages
- [x] First account becomes admin
- [x] argon2id hashing, HttpOnly cookie, CSRF protection, rate limiting
- [x] Profile, password change, host reset script
- [x] Roles, status, timestamps, activity event model
- [x] Connector admin feature (add PCs via IP, model-wise instances, on/off)
- [ ] Test cross-user data isolation (needs runtime test)
- [ ] Gate: full Playwright account lifecycle (needs test suite)

## Phase 3: Chat UI, Sidebar and Status Pill
- [x] Sidebar with Projects, Pinned, Recent sections (specified order)
- [x] Chat actions: rename, pin, delete, search, right-click context menu
- [x] Chat / Code mode dropdown and model routing
- [x] Request queue (backend, max concurrent, position tracking)
- [x] Assistant system prompt in place
- [x] Retry, Like and Dislike under replies with toggle state
- [x] Model preloading endpoint and speed measurements
- [x] Status pill with live updates (SSE + polling fallback)
- [x] Syntax-highlighted code blocks (Shiki, dual-theme, streaming-safe)
- [x] Responsive layouts (mobile overlay sidebar, compact pill, breakpoints)
- [x] Pill-shaped UI throughout (buttons, inputs, containers, bubbles)
- [x] Profile and Settings pages accessible from user popover
- [ ] Gate: two users at once show correct busy, free and online counts (needs runtime test)

## Phase 4: Code Agent
- [x] Workspace domain interfaces (FileEntry, SearchResult, SymbolInfo, DiffEntry, CommandRequest, TaskBackup, AgentStep)
- [x] Directory indexing with .gitignore, binary/secrets skip, language detection
- [x] LocalWorkspace: list_dir, read_file, search_text, find_symbol, write_file, edit_file, run_command, git ops
- [x] Path-escape prevention (resolve + prefix check)
- [x] Agent tools: 10 tools with approval gating for writes/commands
- [x] Agent loop: plan-edit-test workflow, step limits (50), consecutive failure detection (3)
- [x] Diff generation and approval before writes, backup/restore for undo
- [x] @file(path) mentions parsed from prompts
- [x] API routes: /api/workspace/* (9 endpoints), /api/agent/* (8 endpoints)
- [x] Per-user folder permissions (admin sets allowed dirs per user)
- [x] Frontend: AgentView with WorkspacePanel, activity log, approve/reject/cancel/undo
- [x] Code Agent accessible from sidebar
- [ ] Gate: on a sample repo the model fixes a bug and tests pass after approval (needs running model)

## Phase 5: Memory
- [x] Memory domain models (MemoryNode, EntityNode, ChatSummary, ContextUsed, MemoryExport)
- [x] MemoryStore interface with full CRUD, graph ops, export/import, rebuild
- [x] Neo4j adapter with schema constraints, fulltext index, userId isolation on every query
- [x] Last-4-chats rolling summaries with LLM and fallback summarizer
- [x] Background fact extraction (async queue, LLM + fallback, secret detection)
- [x] Hybrid retrieval: fulltext search + 1-2 graph hops for related entities
- [x] ContextUsed builder with token budget, prompt formatter
- [x] Memory CRUD API: 10 endpoints (/api/memory/*)
- [x] Export/import with version validation, preview, merge/replace modes, de-duplication
- [x] Deletion cascade: chat deletion removes only memories sourced solely from that chat
- [x] Graph rebuild endpoint
- [x] Frontend: MemoryManager with search, edit, delete, export download, import with file picker
- [x] Frontend: ContextPanel showing memories and related entities under replies
- [x] Memory accessible from sidebar
- [ ] Gate: a fact is recalled in a new chat, survives export/import, is invisible to other users (needs Neo4j)

## Phase 6: Plugins and Hardening
- [x] Skill domain models (Skill, SkillFrontmatter, SkillValidationResult)
- [x] SkillStore interface with save, get, list, update, delete, enable, disable
- [x] MongoDB skill repository
- [x] Skill validator: zip-slip protection, size limits, file count limits, SKILL.md frontmatter parsing
- [x] Internet-access detection in uploaded skill files
- [x] Skill upload and management API: 8 endpoints (/api/skills/*)
- [x] Slash command parser (parse /name text, load skill, build context)
- [x] Slash command autocomplete endpoint
- [x] Skills never auto-run scripts — command approval required
- [x] Warning if skill needs internet or missing tools
- [x] Backup and restore: MongoDB collections + Neo4j memory, preview before restore
- [x] Backup API: 3 admin endpoints (/api/admin/backup/*)
- [x] Frontend: PluginManager with upload, search, enable/disable, delete
- [x] Frontend: SlashAutocomplete in chat composer (/ triggers popup)
- [x] Plugins accessible from sidebar
- [ ] Gate: malicious zip rejected, skill invoked via slash command, backup restores correctly (needs MongoDB)

## Phase 7: Admin Panel
- [x] Activity tracking: heartbeat ticks, active-time calculation with multi-tab dedup
- [x] Admin overview: total users, online now, active today/7d/30d, model usage with time ranges
- [x] Users table: sort, search, pagination, role badges, status indicators, timestamp display
- [x] Per-user activity: active time, sessions, chats, messages, mode split
- [x] Admin audit log: every admin action recorded, paginated, filterable, CSV export
- [x] Log viewer: stream view with level/component/search filters, errors grouped by cause
- [x] Log detail: related request timeline, acknowledge/resolve
- [x] Log export: CSV and JSON with time range filter
- [x] Unresolved critical entries banner
- [x] Analytics: overview dashboard with activity chart, model usage share bars, token counts
- [x] Analytics: tokens by model/user/day, response times by model, user flow (mode→model→status)
- [x] Warning system: critical (low disk, low memory, no models, unresolved criticals) and warning (queue long, Neo4j offline, error spike, model failures)
- [x] Warning dismiss/snooze
- [x] Privacy notice: visible to all users in settings, states what admin can and cannot see
- [x] Heartbeat API endpoint for client-side activity tracking
- [x] Frontend: AdminPanel with Overview, Users, Audit, Logs, Analytics tabs
- [x] Admin accessible from sidebar (admin-only visibility)
- [ ] Gate: every admin and log function works, all earlier gates still pass (needs MongoDB)

## Phase 8: PC Connector
- [x] Check-in listener on port 8765 (POST /nodes/heartbeat)
- [x] Pairing protocol: code validation, expiry, IP verification, sanitized events
- [x] Approve, reject, disable, enable, drain, undrain status transitions
- [x] Token management: auto-generate on approve, revoke and regenerate
- [x] Pairing code regeneration with expiry tracking
- [x] Drain mode: finish current, take no new requests
- [x] Domain model extended with DRAINING status and draining flag
- [x] Model router: slot tracking, prefer loaded model, least busy routing
- [x] Failover: retry on another PC if fails before first token
- [x] Queue position tracking
- [x] Speed test: reachability, version, model list, latency, tokens per second (short generation)
- [x] 16 connector API endpoints (list, add, update, approve, reject, enable, disable, drain, undrain, revoke, remove, test, events, pairing info, regenerate code, router status)
- [x] Per-PC event log (last 50 events, sanitized)
- [x] Check-in server wired into main.py lifespan (startup/shutdown)
- [x] Model router wired into app state
- [x] Frontend: ConnectorPage with pairing info, add PC form, PC cards with status/models/actions
- [x] PC card: approve/reject/drain/enable/disable/test/revoke/remove actions
- [x] Speed test results: reachability, version, latency, tok/s
- [x] Parallel setting inline edit
- [x] PC detail view: status, heartbeat, allowed users, event log
- [x] Connector accessible from sidebar (admin-only, walkie-talkie icon)
- [x] Auto-refresh every 10 seconds
- [x] Home network mode toggle (already in admin settings)
- [ ] Gate: check-in, pairing, routing all work with simulated PCs (needs MongoDB)

## Missing Dependencies
- MongoDB Community Server — required for all data persistence
- Java JDK — required for Neo4j
- Neo4j Community — required for memory features (Phase 5)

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

## Missing Dependencies
- MongoDB Community Server — required for all data persistence
- Java JDK — required for Neo4j
- Neo4j Community — required for memory features (Phase 5)

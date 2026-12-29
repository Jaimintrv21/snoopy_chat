# Design Decisions

## D001: PyMongo AsyncMongoClient over Motor
Motor is deprecated. Using pymongo's native AsyncMongoClient for all async MongoDB operations.

## D002: Ollama on port 11435
Using 11435 instead of default 11434 to avoid conflicts with any system-installed Ollama.

## D003: HMAC session tokens over JWT
Simpler, no external library needed. HMAC-SHA256 signed JSON payload with expiry.

## D004: Connector feature early (admin settings)
User requested PC connector in admin panel from Phase 1-2 rather than Phase 8. Implemented as CRUD with IP validation, model-wise instance control, and on/off toggle.

## D005: Universal hardware scaling
App detects hardware at startup and categorizes into tiers (minimal/low/mid/mid-high/high). Model recommendations adapt to available RAM and VRAM.

## D006: Brand kit for visual assets only
Brand kit provides logos, SVGs, fonts, and color tokens. TypeScript/design guidance from kit is not followed; build prompt's tech stack takes precedence.

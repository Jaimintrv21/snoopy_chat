---
name: verify-phase
description: Run the build loop verification for the current phase
---

# Verify Phase

Run this verification loop for the current phase:

1. **Lint and type check**: Run `cd frontend && npx tsc --noEmit` and check Python with the backend imports.
2. **Unit tests**: Run `cd backend && python -m pytest tests/ -v` and `cd frontend && npx vitest run`.
3. **Start the app**: Run `start.bat` and verify all services start.
4. **Test features**: Use each new feature manually or via Playwright.
5. **Screenshots**: For UI work, take Playwright screenshots in dark and light at 360px and 1440px.
6. **Review**: Check for requirement gaps, security holes, offline violations, cross-user leaks.
7. **Fix**: Address findings and repeat from step 1.

Exit when all checklist items pass, all tests green, review has no serious finding.
Stop after 5 rounds and report what still fails.

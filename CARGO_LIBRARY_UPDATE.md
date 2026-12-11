# Cargo V5 — Saved source library

Cumulative update for the original Cargo ZIP, including V2–V4 changes. Back up your working tree before extracting. No secrets, database files, fonts or Git metadata are included. Keep your existing `.env`, database and `static/fonts`.

## Use
- Paste title, body, replacement phrase and optionally target airlines. Find & replace is literal, supports case matching and title/body/both, and has a one-step undo (only if the source has not subsequently changed).
- Save template: expires ten hours after creation (updates do not reset the expiry). Save permanently: no expiry. Save buttons create new items; Update loaded item edits the selected item.
- Saved content & templates: search by title, filter, paginate, view/edit, delete, or load and generate normal bulk content directly. Other generation modes are available in the workspace after loading. If no target list was saved, direct bulk generation uses the current target list or asks for one.
- Admin > Saved content: list all owners' saved sources, search titles or owner emails, view and delete. Full-content admin reads and deletions create audit records; user saves/updates/deletes appear in Usage activity. Users can only access their own library; admins have a separate privileged API. Content loaded into a browser or downloaded cannot be remotely erased.

## Deployment
- Existing database initialization creates `saved_sources` (database user needs CREATE TABLE permission). On Vercel use existing PostgreSQL and SECRET_KEY. Local SQLite is supported. Back up production database first.
- Old shared file-based template API is retired. Legacy JSON templates are not automatically imported, because they have no owner identity. Keep a backup and manually re-save legitimate owned content. New data is persistent in the database, not /tmp.
- Expired sources cannot be retrieved through the library at the ten-hour cutoff. Library requests also delete expired rows. To remove rows while idle, set `CARGO_CLEANUP_SECRET` to the same randomly generated value in Vercel project environment variables (Production) and GitHub repository Actions secrets. Redeploy, then enable the included `Expire Cargo templates` workflow and run it manually once. Scheduled runs are requested twice hourly and can be delayed by GitHub; physical deletion is not guaranteed at the precise cutoff. Optional GitHub Actions variable `CARGO_CLEANUP_URL` overrides the default production endpoint. Do not commit the secret. Backup retention is separate.
- Browser PDF exports, theme and original four generation modes are preserved. Existing client-side export audit limitations remain.

## Tests
Run `python -m pip install -r requirements.txt` and `python scripts/test_saved_library.py` (temporary SQLite DB only) before pushing. `python scripts/test_admin_activity.py` is also included. Browser test requires development dependencies Jinja2 and Playwright, plus Chromium (`CARGO_CHROMIUM` may point to its executable): `python scripts/test_library_browser.py`. The browser test uses a mocked API, not the database. Python and JS syntax and mock browser tests passed; real Flask/Neon integration and live deployment have not been tested in the preparation environment.

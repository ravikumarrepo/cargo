# Cargo workspace update

This is an overlay for the existing Cargo repository, not a replacement Git repository. Extract the patch ZIP directly into your existing project folder, allowing replacement of matching files. Do not delete the existing `.git`, `.env`, database, migrations or `static/fonts/NotoColorEmoji.ttf` (already present in the uploaded original source). No font, credentials, local databases or Git metadata are distributed in this patch.

## Local setup (Windows PowerShell)

```powershell
cd D:\cargo
python -m pip install -r requirements.txt
Test-Path static\fonts\NotoColorEmoji.ttf
python app.py
```

The font check must return `True`. Open http://127.0.0.1:5000/ and sign in as usual. If starting from a new local database, set `ADMIN_EMAIL` and `ADMIN_PASSWORD` before launching to seed the first administrator; existing users are not overwritten. Your `.env` is now read before configuration is initialized. For Vercel, keep your existing database and secret environment variables; `DATABASE_URL` must be a persistent PostgreSQL connection string and `SECRET_KEY` must be configured. The psycopg 3 driver is selected explicitly for conventional PostgreSQL URLs. Do not commit `.env` or database files.

## Main workflow

Enter title, content, original airline name (optional if using `{{AIRLINE_NAME}}`), and a list of target airlines. Choose one of four actions: original copy-ready content, original bulk PDF ZIP, copy-ready content with varied titles, or bulk PDF ZIP with varied titles. Edit and navigate generated results, then copy or download again. Varied titles retain the source words (after airline replacement), replace decorative edge emojis, and append neutral framing terms. They do not invent new airline facts or paraphrase protected keywords. The body remains the same except for airline substitution. Review all factual claims before publishing, since airlines can have different policies.

PDFs are rendered on the user's device and packaged in a ZIP without a backend upload, Chromium installation, or external JS library. They are image-based A4 PDFs; the page text cannot be selected or searched directly. Copy the editable title and body in Cargo for reusable text. Emoji availability depends on the included existing font and browser fallback; newest or unsupported sequences may differ. Browser memory limits still apply (split large batches; 450 MB safety limit). PDF files are not stored on the server. The old standalone `/static/cargo-generator.html` and `/generator` now redirect to the authenticated workspace. Old server-side PDF APIs return HTTP 410. The original login, registration, admin and existing database model are retained. Legacy template endpoints remain for compatibility but are not exposed in the new workspace. On Vercel their file storage is temporary.

## Push to your existing GitHub repository

```powershell
git status
git add app.py config.py requirements.txt vercel.json render.yaml services/__init__.py templates/index.html static/css/workspace.css static/js/workspace.js static/cargo-generator.html tests.py scripts/test_workspace.py CARGO_UPDATE.md
git commit -m "Simplify Cargo and move emoji PDF export to browser"
git push origin main
```

If the repository is linked to Vercel and automatic deployments are enabled, pushing triggers deployment. Remove any dashboard-level Playwright installation build command if you previously added one. Verify Vercel deployment logs and login before testing ZIP generation on the homepage. No live deployment was changed by this patch.

## Verification

- Python syntax compilation and 24 existing non-PDF unit tests passed.
- Chromium smoke test with mocked session and original font: exact/varied content modes, navigation, multi-page PDF, 100 unique varied PDFs in a valid ZIP and original-title bulk ZIP passed. The PDF was opened in PyMuPDF and visually reviewed. The smoke test does not exercise the actual Flask/Neon authentication or deployed Vercel instance.
- Optional local browser smoke test: `pip install playwright pymupdf`, `python -m playwright install chromium`, `python scripts/test_workspace.py`. Playwright is not required by the deployed app.

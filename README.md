# DorkDashboard

DorkDashboard is a Flask-based security dashboard for reviewing suspicious search results, confidence scores, and screenshot previews.

![DorkDashboard preview](assets/dashboard-preview.svg)

## Features

- SQLite scan history
- Screenshot capture
- Confidence scoring
- Roblox-inspired UI
- Search filtering
- Vercel deployment support

## Quick start

1. Create a Python virtual environment and install dependencies:

```powershell
python -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt
```

2. Install Playwright browser binaries:

```powershell
playwright install chromium
```

3. Set your SerpAPI key before running the scanner:

```powershell
$env:SERPAPI_KEY="your-api-key"
```

4. Run the scanner to refresh scanner history and screenshots:

```powershell
python scanner.py
```

5. Start the Flask dashboard:

```powershell
python app.py
```

Open `http://127.0.0.1:5000` in your browser.

## Packaging for sharing

- Do not include the `.git/` directory when exporting the repository as a ZIP.
- Keep `results.json` empty in shared repositories to avoid committing personal scan data.
- This repo already ignores `results.json`, `scan_cache.json`, `scan_history.db`, and `static/screenshots/*` via `.gitignore`.

## Vercel deploy

This project includes `vercel.json` for Python app deployment. For local preview, run the Flask app normally.

If your deployment environment uses a serverless Python runtime, make sure `requirements.txt` includes Flask and Playwright dependencies. The scanner itself is intended to run in a regular environment.

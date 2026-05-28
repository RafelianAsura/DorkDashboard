# Recon Dashboard

Flask-based recon dashboard for reviewing suspicious search results and screenshots.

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

4. Run the scanner to refresh `results.json` and generated screenshots:

```powershell
python scanner.py
```

5. Start the Flask dashboard:

```powershell
python app.py
```

Open `http://127.0.0.1:5000` in the browser.

## Vercel deploy

This project includes `vercel.json` for Python app deployment. For local preview, run the Flask app normally. For deployment, connect the repo to Vercel and let the build pick up `app.py`.

If the environment uses a serverless Python runtime, make sure `requirements.txt` includes Flask and Playwright dependencies. The scanner itself is local and should be run in a regular environment.

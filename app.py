import json
import sqlite3
from pathlib import Path

from flask import Flask, render_template, url_for

app = Flask(__name__)

BASE_DIR = Path(__file__).resolve().parent
DATABASE_FILE = BASE_DIR / "scan_history.db"
RESULTS_FILE = BASE_DIR / "results.json"


def load_results():
    # Prefer the SQLite history database; fall back to results.json if DB missing or empty
    if DATABASE_FILE.exists():
        try:
            conn = sqlite3.connect(str(DATABASE_FILE))
            conn.row_factory = sqlite3.Row
            cur = conn.cursor()
            cur.execute(
                """
                SELECT domain, keyword, title, link, score, confidence_label, screenshot, screenshot_status, scanned_at
                FROM scan_results_history
                """
            )
            rows = cur.fetchall()
            results = []
            for r in rows:
                score = int(r["score"] or 0)
                label = r["confidence_label"] or ("HIGH" if score >= 10 else "MEDIUM" if score >= 6 else "LOW")
                results.append({
                    "domain": r["domain"],
                    "keyword": r["keyword"],
                    "title": r["title"],
                    "link": r["link"],
                    "score": score,
                    "confidence_label": label,
                    "screenshot": r["screenshot"],
                    "screenshot_status": r["screenshot_status"],
                    "scanned_at": r["scanned_at"],
                })
            conn.close()
            if results:
                return results
        except Exception:
            # If DB read fails, fall back to JSON
            pass

    # Fallback: keep compatibility with existing results.json
    if not RESULTS_FILE.exists():
        return []

    try:
        with RESULTS_FILE.open("r", encoding="utf-8") as handle:
            data = json.load(handle)
    except json.JSONDecodeError:
        return []

    if not isinstance(data, list):
        return []

    return data


@app.route("/")
def index():
    raw_results = load_results()

    results = []
    for item in raw_results:
        screenshot = item.get("screenshot")
        preview_url = None

        if screenshot:
            normalized = screenshot.replace("\\", "/")
            normalized = normalized.lstrip("./")
            if normalized.startswith("static/"):
                normalized = normalized[len("static/") :]
            preview_url = url_for("static", filename=normalized) if normalized else None

        total_score = int(item.get("score", 0))
        label = item.get("confidence_label") or ("HIGH" if total_score >= 10 else "MEDIUM" if total_score >= 5 else "LOW")

        results.append({
            **item,
            "score": total_score,
            "confidence_label": label,
            "preview_url": preview_url,
            "search_term": f"{item.get('domain', '')} {item.get('keyword', '')}".strip(),
        })

    results.sort(key=lambda item: (-int(item["score"]), item.get("scanned_at", ""), item.get("title", "")))

    total = len(results)
    high = sum(1 for item in results if item["confidence_label"] == "HIGH")
    medium = sum(1 for item in results if item["confidence_label"] == "MEDIUM")
    low = sum(1 for item in results if item["confidence_label"] == "LOW")
    last_scan = max((item.get("scanned_at") for item in results if item.get("scanned_at")), default=None)

    summary = {
        "total": total,
        "high": high,
        "medium": medium,
        "low": low,
        "last_scan": last_scan,
    }

    return render_template(
        "index.html",
        results=results,
        summary=summary,
    )


@app.route("/history")
def history():
    runs = []
    if DATABASE_FILE.exists():
        try:
            conn = sqlite3.connect(str(DATABASE_FILE))
            conn.row_factory = sqlite3.Row
            cur = conn.cursor()
            cur.execute("SELECT run_id, scanned_at, total_results FROM scan_runs ORDER BY run_id DESC")
            rows = cur.fetchall()
            for r in rows:
                runs.append({
                    "run_id": r["run_id"],
                    "scanned_at": r["scanned_at"],
                    "total_results": r["total_results"],
                })
            conn.close()
        except Exception:
            runs = []

    return render_template("history.html", runs=runs)


if __name__ == "__main__":
    app.run(debug=True, host="0.0.0.0", port=5000)
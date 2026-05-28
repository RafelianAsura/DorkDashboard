import json
from pathlib import Path

from flask import Flask, render_template, url_for

app = Flask(__name__)

RESULTS_FILE = Path("results.json")


def load_results():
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


if __name__ == "__main__":
    app.run(debug=True, host="0.0.0.0", port=5000)
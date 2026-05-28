import json
import logging
import os
import sqlite3
import time
from pathlib import Path
from urllib.parse import urlparse

import requests
from playwright.sync_api import sync_playwright

BASE_DIR = Path(__file__).resolve().parent
RESULTS_FILE = BASE_DIR / "results.json"
CACHE_FILE = BASE_DIR / "scan_cache.json"
DATABASE_FILE = BASE_DIR / "scan_history.db"
SCREENSHOT_DIR = BASE_DIR / "static" / "screenshots"
SCREENSHOT_DIR.mkdir(parents=True, exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s"
)
LOGGER = logging.getLogger("recon-scanner")

SERPAPI_KEY = os.getenv("SERPAPI_KEY") or "4e2e9615fa9c2a9cb35d34323364f5f90b284f48323a546b9340d77ee2bec349"

DOMAINS = [
    "bekasikota.go.id",
    "rsud.bekasikota.go.id"
]

KEYWORDS = [
    "slot",
    "gacor",
    "casino",
    "maxwin",
    "slot88",
    "pragmatic",
    "scatter",
    "777"
]

EXCLUDES = [
    "judi online",
    "tolak judi",
    "himbauan",
    "berita",
    "sosialisasi",
    "kampanye",
    "pemkot",
    "ojk",
    "blokir",
    "diblokir",
    "stop judi",
    "pinjol",
    "car free day",
    "video",
    "galeri",
    "pengumuman",
    "hibah",
    "seminar",
    "workshop",
    "touring",
    "kompetisi",
    "kesehatan",
    "rsud",
    "dinas",
    "puskesmas"
]

BLACKLIST_EXTENSIONS = (".pdf", ".mp4", ".jpg", ".jpeg", ".png")
EXCLUDE_PATHS = ("/video", "/galeri", "/berita")


def init_history_db():
    connection = sqlite3.connect(DATABASE_FILE)
    try:
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS scan_runs (
                run_id INTEGER PRIMARY KEY AUTOINCREMENT,
                scanned_at TEXT NOT NULL,
                total_results INTEGER NOT NULL
            )
            """
        )
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS scan_results_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                run_id INTEGER NOT NULL,
                domain TEXT,
                keyword TEXT,
                title TEXT,
                link TEXT,
                score INTEGER,
                confidence_label TEXT,
                screenshot TEXT,
                screenshot_status TEXT,
                scanned_at TEXT,
                FOREIGN KEY(run_id) REFERENCES scan_runs(run_id)
            )
            """
        )
        connection.execute("CREATE INDEX IF NOT EXISTS idx_scan_results_history_link ON scan_results_history(link)")
        connection.commit()
    finally:
        connection.close()


def load_existing_results():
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


def load_cache():
    if not CACHE_FILE.exists():
        return set()

    try:
        with CACHE_FILE.open("r", encoding="utf-8") as handle:
            data = json.load(handle)
    except json.JSONDecodeError:
        return set()

    if not isinstance(data, dict):
        return set()

    links = data.get("links") or []
    return set(links)


def save_cache(scanned_links):
    payload = {
        "saved_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "links": sorted(scanned_links)
    }

    with CACHE_FILE.open("w", encoding="utf-8") as handle:
        json.dump(payload, handle, indent=2, ensure_ascii=False)


def label_for_score(score):
    if score >= 10:
        return "HIGH"
    if score >= 6:
        return "MEDIUM"
    return "LOW"


def normalize_link(link):
    parsed = urlparse(link)
    clean = parsed._replace(query="", fragment="")
    normalized = clean.geturl().rstrip("/")
    return normalized.lower()


def score_result(title, url, snippet):
    score = 0

    suspicious = {
        "slot": 2,
        "gacor": 3,
        "maxwin": 3,
        "casino": 3,
        "777": 2,
        "scatter": 3,
        "pragmatic": 4,
        "slot88": 4,
        "rtp": 4,
        "bonus": 2,
        "jackpot": 3
    }

    combined = f"{title} {url} {snippet}".lower()

    for word, value in suspicious.items():
        if word in combined:
            score += value

    suspicious_paths = [
        "/slot",
        "/casino",
        "/gacor",
        "/maxwin",
        "/pragmatic"
    ]

    for path in suspicious_paths:
        if path in url.lower():
            score += 5

    if "slot" in combined and "gacor" in combined:
        score += 3

    if "maxwin" in combined and "777" in combined:
        score += 2

    if any(x in url.lower() for x in ["wp-content", "uploads", "login"]):
        score += 1

    if any(x in combined for x in ["kesehatan", "puskesmas", "rsud", "dinas"]):
        score -= 2

    return max(score, 0)


def should_skip(link, title, snippet):
    parsed = urlparse(link)
    path = (parsed.path or "").lower()
    combined = f"{title} {snippet} {link}".lower()

    if any(path.endswith(ext) for ext in BLACKLIST_EXTENSIONS):
        return True

    if any(exclude_path in path for exclude_path in EXCLUDE_PATHS):
        return True

    if any(term in combined for term in EXCLUDES):
        return True

    if path.endswith("/"):
        path = path.rstrip("/")

    return False


def screenshot_page(url, filename):
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True, args=["--no-sandbox"])
            page = browser.new_page()
            page.set_default_timeout(10000)
            page.set_default_navigation_timeout(10000)
            LOGGER.info("screenshot start | %s", url)

            page.goto(url, timeout=10000, wait_until="domcontentloaded")
            page.wait_for_timeout(1500)

            relative_path = f"screenshots/{filename}.png"
            absolute_path = SCREENSHOT_DIR / f"{filename}.png"

            page.screenshot(path=str(absolute_path), full_page=True)
            browser.close()
            return relative_path

    except Exception as exc:
        LOGGER.warning("screenshot failed | %s | %s", url, exc)
        return None


def save_history_entry(connection, run_id, result):
    connection.execute(
        """
        INSERT INTO scan_results_history (
            run_id, domain, keyword, title, link, score, confidence_label,
            screenshot, screenshot_status, scanned_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            run_id,
            result["domain"],
            result["keyword"],
            result["title"],
            result["link"],
            result["score"],
            result["confidence_label"],
            result["screenshot"],
            result["screenshot_status"],
            result["scanned_at"],
        ),
    )


def scan():
    init_history_db()

    if not SERPAPI_KEY or SERPAPI_KEY == "CHANGE_ME":
        LOGGER.error("SERPAPI_KEY missing. Set env var SERPAPI_KEY or edit scanner.py.")
        return []

    scanned_at = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    existing_results = load_existing_results()
    cached_links = load_cache()

    deduped_existing = []
    seen_existing = set()
    for item in existing_results:
        link = item.get("link")
        canonical_link = normalize_link(link) if link else None
        if canonical_link and canonical_link not in seen_existing:
            item["link"] = link
            deduped_existing.append(item)
            seen_existing.add(canonical_link)

    scan_results = []
    seen_links = set(seen_existing)

    connection = sqlite3.connect(DATABASE_FILE)
    connection.execute(
        "INSERT INTO scan_runs (scanned_at, total_results) VALUES (?, ?)",
        (scanned_at, 0)
    )
    run_id = connection.execute("SELECT last_insert_rowid()").fetchone()[0]
    connection.commit()

    LOGGER.info("scan started | run=%s", run_id)

    try:
        for domain in DOMAINS:
            for keyword in KEYWORDS:
                LOGGER.info("scan domain=%s keyword=%s", domain, keyword)

                query = f"{keyword} site:{domain}"
                params = {
                    "q": query,
                    "api_key": SERPAPI_KEY,
                    "engine": "google",
                    "num": 10
                }

                try:
                    response = requests.get(
                        "https://serpapi.com/search.json",
                        params=params,
                        timeout=20
                    )
                    response.raise_for_status()
                    payload = response.json()
                except Exception as exc:
                    LOGGER.warning("search failed | domain=%s keyword=%s | %s", domain, keyword, exc)
                    time.sleep(2)
                    continue

                organic_results = payload.get("organic_results", [])

                for entry in organic_results:
                    title = entry.get("title", "")
                    link = (entry.get("link") or "").strip()
                    snippet = entry.get("snippet", "")

                    if not link:
                        continue

                    canonical_link = normalize_link(link)

                    if should_skip(canonical_link, title, snippet):
                        LOGGER.info("skip false positive | %s", title)
                        continue

                    if canonical_link in cached_links:
                        LOGGER.info("cache hit | %s", link)
                        continue

                    if canonical_link in seen_links:
                        LOGGER.info("dedupe hit | %s", link)
                        continue

                    score = score_result(title, link, snippet)
                    LOGGER.info("score=%s title=%s url=%s", score, title, link)

                    if score < 6:
                        LOGGER.info("skip low confidence | %s", link)
                        continue

                    filename = str(int(time.time()))
                    screenshot = screenshot_page(link, filename)
                    label = label_for_score(score)

                    result = {
                        "domain": domain,
                        "keyword": keyword,
                        "title": title,
                        "link": link,
                        "snippet": snippet,
                        "score": score,
                        "confidence_label": label,
                        "screenshot": screenshot,
                        "screenshot_status": "available" if screenshot else "unavailable",
                        "scanned_at": scanned_at,
                    }

                    scan_results.append(result)
                    seen_links.add(canonical_link)
                    cached_links.add(canonical_link)
                    save_history_entry(connection, run_id, result)
                    LOGGER.info("valid result | score=%s label=%s title=%s", score, label, title)

                time.sleep(2)

    finally:
        connection.execute(
            "UPDATE scan_runs SET total_results = ? WHERE run_id = ?",
            (len(scan_results), run_id)
        )
        connection.commit()
        connection.close()

    merged_results = deduped_existing + scan_results
    final_results = []
    seen_links = set()
    for item in merged_results:
        link = item.get("link")
        canonical_link = normalize_link(link) if link else None
        if not canonical_link or canonical_link in seen_links:
            continue
        seen_links.add(canonical_link)
        final_results.append(item)

    final_results.sort(key=lambda item: (-item["score"], item.get("title", "")))

    RESULTS_FILE.write_text(
        json.dumps(final_results, indent=4, ensure_ascii=False),
        encoding="utf-8"
    )
    save_cache(cached_links)

    LOGGER.info("scan complete | total=%s | history_run=%s", len(final_results), run_id)
    return final_results


if __name__ == "__main__":
    scan()
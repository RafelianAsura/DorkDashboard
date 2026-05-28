import json
import logging
import os
import time
from pathlib import Path
from urllib.parse import urlparse

import requests
from playwright.sync_api import sync_playwright

BASE_DIR = Path(__file__).resolve().parent
RESULTS_FILE = BASE_DIR / "results.json"
CACHE_FILE = BASE_DIR / "scan_cache.json"
SCREENSHOT_DIR = BASE_DIR / "static" / "screenshots"
SCREENSHOT_DIR.mkdir(parents=True, exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s"
)
LOGGER = logging.getLogger("recon-scanner")

SERPAPI_KEY = os.getenv("SERPAPI_KEY") or "CHANGE_ME"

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
    if score >= 5:
        return "MEDIUM"
    return "LOW"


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

    if any(x in url.lower() for x in ["wp-content", "uploads", "login"]):
        score += 1

    return score


def should_skip(link):
    parsed = urlparse(link)
    path = (parsed.path or "").lower()

    if any(path.endswith(ext) for ext in BLACKLIST_EXTENSIONS):
        return True

    if any(exclude_path in path for exclude_path in EXCLUDE_PATHS):
        return True

    return False


def screenshot_page(url, filename):
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True, args=["--no-sandbox"])
            page = browser.new_page()
            LOGGER.info("screenshot start | %s", url)

            page.goto(url, timeout=15000, wait_until="domcontentloaded")

            relative_path = f"screenshots/{filename}.png"
            absolute_path = SCREENSHOT_DIR / f"{filename}.png"

            page.screenshot(path=str(absolute_path), full_page=True)
            page.close()
            browser.close()

            return relative_path

    except Exception as exc:
        LOGGER.warning("screenshot failed | %s | %s", url, exc)
        return None


def scan():
    if not SERPAPI_KEY or SERPAPI_KEY == "CHANGE_ME":
        LOGGER.error("SERPAPI_KEY missing. Set env var SERPAPI_KEY or edit scanner.py.")
        return []

    existing_results = load_existing_results()
    cached_links = load_cache()

    deduped_existing = []
    seen_existing = set()
    for item in existing_results:
        link = item.get("link")
        if link and link not in seen_existing:
            deduped_existing.append(item)
            seen_existing.add(link)

    scan_results = []
    seen_links = set(seen_existing)

    LOGGER.info("scan started")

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

                combined = f"{title} {snippet} {link}".lower()

                if any(item in combined for item in EXCLUDES):
                    LOGGER.info("skip false positive | %s", title)
                    continue

                if should_skip(link):
                    LOGGER.info("skip blacklist path | %s", link)
                    continue

                if link in cached_links:
                    LOGGER.info("cache hit | %s", link)
                    continue

                if link in seen_links:
                    LOGGER.info("dedupe hit | %s", link)
                    continue

                score = score_result(title, link, snippet)
                LOGGER.info("score=%s title=%s url=%s", score, title, link)

                if score < 5:
                    LOGGER.info("skip low confidence | %s", link)
                    continue

                scanned_at = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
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
                seen_links.add(link)
                cached_links.add(link)
                LOGGER.info("valid result | score=%s label=%s title=%s", score, label, title)

            time.sleep(2)

    merged_results = deduped_existing + scan_results
    final_results = []
    seen_links = set()
    for item in merged_results:
        link = item.get("link")
        if not link or link in seen_links:
            continue
        seen_links.add(link)
        final_results.append(item)

    final_results.sort(key=lambda item: (-item["score"], item.get("title", "")))

    RESULTS_FILE.write_text(
        json.dumps(final_results, indent=4, ensure_ascii=False),
        encoding="utf-8"
    )
    save_cache(cached_links)

    LOGGER.info("scan complete | total=%s", len(final_results))
    return final_results


if __name__ == "__main__":
    scan()
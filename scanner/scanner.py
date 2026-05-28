from serpapi import GoogleSearch

import requests
import json
import os
import time

from bs4 import BeautifulSoup
from datetime import datetime

import schedule

from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options

# =========================
# CONFIG
# =========================

SERP_API_KEY = "4e2e9615fa9c2a9cb35d34323364f5f90b284f48323a546b9340d77ee2bec349"

TELEGRAM_TOKEN = "8776854907:AAGo_TmuhWQc6JWMU7FFj_JCj4lRlZJud4A"

CHAT_ID = "7203448575"

DOMAINS = [

    "bekasikota.go.id",
    "rsud.bekasikota.go.id"
]

KEYWORDS = [

    "slot",
    "gacor",
    "maxwin",
    "casino",
    "slot88",
    "pragmatic",
    "rtp",
    "togel"
]

SUSPICIOUS_PATTERNS = [

    "slot gacor",
    "maxwin",
    "rtp live",
    "casino online",
    "pragmatic play",
    "deposit",
    "daftar slot",
    "link alternatif",
    "slot88",
    "judi online",
    "server thailand",
    "scatter hitam"
]

EXCLUDES = [

    "anti judi",
    "tolak judi",
    "himbauan",
    "edukasi",
    "sosialisasi",
    "seminar",
    "pengumuman",
    "berita"
]

RESULT_FILE = "../results.json"

SCREENSHOT_DIR = "../assets/screenshots"

# =========================
# LOAD JSON
# =========================

if os.path.exists(RESULT_FILE):

    with open(
        RESULT_FILE,
        "r",
        encoding="utf-8"
    ) as f:

        try:
            results = json.load(f)

        except:
            results = []

else:
    results = []

existing_links = {
    x["link"]
    for x in results
}

# =========================
# TELEGRAM
# =========================

def send_telegram(msg):

    url = (
        f"https://api.telegram.org/bot"
        f"{TELEGRAM_TOKEN}/sendMessage"
    )

    data = {

        "chat_id": CHAT_ID,
        "text": msg
    }

    try:
        requests.post(
            url,
            data=data,
            timeout=10
        )

    except:
        pass

# =========================
# SCREENSHOT
# =========================

def take_screenshot(url, filename):

    try:

        chrome_options = Options()

        chrome_options.add_argument(
            "--headless"
        )

        chrome_options.add_argument(
            "--disable-gpu"
        )

        service = Service(
            "chromedriver.exe"
        )

        driver = webdriver.Chrome(

            service=service,

            options=chrome_options
        )

        driver.set_window_size(
            1400,
            1000
        )

        driver.get(url)

        time.sleep(3)

        path = (
            f"{SCREENSHOT_DIR}/{filename}"
        )

        driver.save_screenshot(path)

        driver.quit()

        return path

    except:

        return None

# =========================
# ANALYZE
# =========================

def analyze_page(url):

    try:

        response = requests.get(

            url,

            timeout=10,

            headers={
                "User-Agent":
                "Mozilla/5.0"
            }

        )

        html = response.text.lower()

        soup = BeautifulSoup(
            html,
            "html.parser"
        )

        title = ""

        if soup.title:
            title = soup.title.text

        full = (
            title + " " + html
        ).lower()

        # exclude
        for bad in EXCLUDES:

            if bad in full:
                return None

        score = 0

        found = []

        for pattern in SUSPICIOUS_PATTERNS:

            count = full.count(pattern)

            if count > 0:

                score += count

                found.append(pattern)

        # redirect
        if "window.location" in html:
            score += 3

        if "location.href" in html:
            score += 3

        if "iframe" in html:
            score += 2

        if score < 5:
            return None

        severity = "LOW"

        if score >= 15:
            severity = "CRITICAL"

        elif score >= 10:
            severity = "HIGH"

        elif score >= 5:
            severity = "MEDIUM"

        return {

            "score": score,
            "severity": severity,
            "patterns": found,
            "title": title
        }

    except:

        return None

# =========================
# SCAN ENGINE
# =========================

def scan():

    global results

    print("\n=== SCAN START ===")

    for domain in DOMAINS:

        print(f"\n[+] {domain}")

        for keyword in KEYWORDS:

            query = (
                f'"{keyword}" '
                f'site:{domain}'
            )

            print(f"  -> {query}")

            params = {

                "engine": "google",

                "q": query,

                "api_key": SERP_API_KEY,

                "num": 5
            }

            try:

                search = GoogleSearch(params)

                data = search.get_dict()

            except:

                continue

            if "organic_results" \
                not in data:

                continue

            for result in data[
                "organic_results"
            ]:

                link = result.get(
                    "link",
                    ""
                )

                title = result.get(
                    "title",
                    ""
                )

                if link in existing_links:
                    continue

                if ".pdf" in link:
                    continue

                print("     checking")

                analysis = analyze_page(
                    link
                )

                if not analysis:
                    continue

                existing_links.add(link)

                # screenshot
                filename = (
                    f"{int(time.time())}.png"
                )

                screenshot = take_screenshot(

                    link,
                    filename
                )

                item = {

                    "domain": domain,

                    "title": title,

                    "score":
                        analysis["score"],

                    "severity":
                        analysis["severity"],

                    "keyword": keyword,

                    "patterns":
                        analysis["patterns"],

                    "link": link,

                    "screenshot":
                        screenshot,

                    "time":

                        datetime.now()
                        .strftime(
                            "%Y-%m-%d %H:%M"
                        )
                }

                results.append(item)

                msg = f"""

🚨 DORK ALERT

🌐 Domain:
{domain}

⚠️ Severity:
{analysis["severity"]}

📊 Score:
{analysis["score"]}

🔍 Keyword:
{keyword}

📄 Title:
{title}

🔗 Link:
{link}

"""

                send_telegram(msg)

                print(
                    f"     [VALID] "
                    f"{analysis['severity']}"
                )

    with open(

        RESULT_FILE,

        "w",

        encoding="utf-8"

    ) as f:

        json.dump(

            results,

            f,

            indent=4,

            ensure_ascii=False
        )

    print("\n=== SCAN DONE ===")

# =========================
# AUTO SCHEDULER
# =========================

schedule.every(30).minutes.do(scan)

scan()

while True:

    schedule.run_pending()

    time.sleep(1)
#!/usr/bin/env python3
"""
Daily Synthetic Rubber (PBR/BR) Industry Intelligence
Uses Google News RSS (EN + ZH) with proper summaries. Fast and reliable.
"""

import os
import re
import time
import datetime
import requests
import feedparser
from html import unescape
from urllib.parse import quote

RESEND_API_KEY = os.environ["RESEND_API_KEY"]
TO_EMAIL = "paulhsieh640919@gmail.com"
HEADERS = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7)"}

# (hl, gl, ceid) for each language code
LANG_PARAMS = {
    "en":    ("en",    "US", "US:en"),
    "en-EU": ("en",    "GB", "GB:en"),   # UK/Europe English sources
    "zh":    ("zh-TW", "TW", "TW:zh-Hant"),
    "zh-CN": ("zh-CN", "CN", "CN:zh-Hans"),
    "ko":    ("ko",    "KR", "KR:ko"),
    "ja":    ("ja",    "JP", "JP:ja"),
    "de":    ("de",    "DE", "DE:de"),
}

SEARCHES = {
    "enterprise": [
        # 歐洲大廠：Lanxess/Arlanxeo(德)、BASF(德)、Trinseo(比)、Versalis(義)
        ("en-EU", "Lanxess Arlanxeo BASF Trinseo Versalis synthetic rubber 2026", 3),
        # 亞洲：日本大廠（JSR、日本ゼオン、旭化成、ENEOS）
        ("en",    "JSR Zeon Asahi Kasei ENEOS polybutadiene rubber Japan 2026", 3),
        # 亞洲：韓國大廠（錦湖石化、LG化學、樂天化學）
        ("en",    "Kumho Petrochemical LG Chem Lotte Chemical polybutadiene Korea 2026", 3),
        # 中東：沙烏地 Aramco / SABIC（Arlanxeo 母公司）
        ("en",    "Arlanxeo Saudi Aramco SABIC synthetic rubber Middle East 2026", 3),
        # 台灣 / 東南亞（繁體中文）
        ("zh",    "順丁橡膠 台橡 長春 奇美 企業 擴產 財報 東南亞", 3),
        # 中國大陸（簡體中文）：燕山石化、中石化、大慶、齊魯
        ("zh-CN", "燕山石化 齊魯石化 合成橡膠 順丁橡膠 企業 生產 擴產", 3),
        # 韓語原文（금호석유화학 = 錦湖石化）
        ("ko",    "합성고무 폴리부타디엔 금호석유화학 LG화학 롯데케미칼 생산", 3),
        # 日語原文
        ("ja",    "合成ゴム ポリブタジエン JSR 日本ゼオン 旭化成 生産設備", 3),
    ],
    "price": [
        # 全球丁二烯現貨（英文，涵蓋亞歐）
        ("en",    "butadiene price Asia Europe spot contract market 2026", 3),
        # BR/PBR 報價
        ("en",    "polybutadiene BR rubber price Asia contract FOB 2026", 2),
        # 台灣 / 東亞（繁體中文）
        ("zh",    "丁二烯 BR 順丁橡膠 價格 行情 亞洲", 2),
        # 中國大陸現貨行情（簡體中文）
        ("zh-CN", "丁二烯 順丁橡膠 現貨價格 行情 化工", 2),
        # 韓語報價
        ("ko",    "부타디엔 BR고무 가격 동향 아시아 유럽", 2),
    ],
    "tire": [
        # 亞歐全球主要輪胎廠
        ("en",    "Bridgestone Michelin Continental Hankook Sumitomo tire rubber demand 2026", 2),
        # 全球輪胎供需趨勢（英文）
        ("en-EU", "tire industry synthetic rubber demand Europe Asia global 2026", 2),
        # 台灣 / 東亞（繁體中文）
        ("zh",    "輪胎 橡膠 需求 普利司通 米其林 大陸集團 韓泰 住友", 2),
        # 日語：日系輪胎廠
        ("ja",    "タイヤ 合成ゴム 需要 ブリヂストン 住友ゴム 横浜ゴム 東洋ゴム", 2),
    ],
    "policy": [
        # EUDR / 關稅 / 貿易政策（英文全球）
        ("en",    "synthetic rubber EUDR tariff trade policy regulation global 2026", 3),
        # 永續 / 生物基橡膠（英文）
        ("en-EU", "rubber sustainability bio-based circular economy decarbonization 2026", 3),
        # 德語：EUDR 歐洲監管（最直接的歐盟法規來源）
        ("de",    "Synthetikkautschuk EUDR Regulierung Nachhaltigkeit Kautschuk 2026", 3),
        # 台灣（繁體中文）
        ("zh",    "合成橡膠 關稅 EUDR 法規 永續 碳中和 政策", 3),
        # 中國大陸（簡體中文）：環保政策、貿易
        ("zh-CN", "合成橡膠 貿易政策 環境監管 可持續發展 碳排放 橡膠", 3),
    ],
}

LABELS = {
    "enterprise": "【企業動態】",
    "price":      "【原料與價格】",
    "tire":       "【輪胎產業需求】",
    "policy":     "【政策與永續】",
}


def clean(text: str) -> str:
    if not text:
        return ""
    text = re.sub(r'<[^>]+>', ' ', text)
    text = unescape(text)
    return re.sub(r'\s+', ' ', text).strip()


def fetch_gnews(query: str, lang: str = "en", days: int = 2) -> list:
    """Fetch Google News RSS with a 15s timeout."""
    hl, gl, ceid = LANG_PARAMS.get(lang, ("en", "US", "US:en"))
    url = (f"https://news.google.com/rss/search?q={quote(query)}"
           f"+when:{days}d&hl={hl}&gl={gl}&ceid={ceid}")
    try:
        resp = requests.get(url, headers=HEADERS, timeout=15)
        resp.raise_for_status()
        feed = feedparser.parse(resp.text)
        results = []
        for entry in feed.entries[:4]:
            title = clean(entry.get("title", ""))
            # Remove trailing " - Source Name"
            title = re.sub(r'\s+[-–]\s+\S.*$', '', title).strip()
            summary = clean(entry.get("summary", ""))
            # Google News summary often repeats the title; remove if so
            if summary.lower().startswith(title.lower()[:40]):
                summary = summary[len(title):].strip().lstrip('.-– ')
            if not title:
                continue
            results.append({
                "title":   title,
                "link":    entry.get("link", ""),
                "source":  entry.get("source", {}).get("title", ""),
                "summary": summary,
            })
        return results
    except Exception as e:
        print(f"  ⚠ [{query[:35]}]: {e}")
        return []


def deduplicate(items: list) -> list:
    seen, unique = set(), []
    for item in items:
        key = item["title"][:60].lower()
        if key and key not in seen:
            seen.add(key)
            unique.append(item)
    return unique


def build_email(news_by_cat: dict) -> str:
    today = datetime.date.today().strftime("%Y/%m/%d")
    lines = [
        f"📅 全球人造橡膠(PBR 順丁橡膠)產業情報 — {today}",
        "=" * 60,
        "",
    ]

    for cat, label in LABELS.items():
        items = deduplicate(news_by_cat.get(cat, []))[:4]
        lines.append(label)
        lines.append("=" * 60)

        if not items:
            lines += ["  (今日無重大消息)", ""]
            continue

        for i, item in enumerate(items, 1):
            src = f"[{item['source']}]" if item.get("source") else ""
            lines.append(f"{i}. {src} {item['title']}")
            lines.append(f"   🔗 {item['link']}")
            # Show summary if available and meaningful
            summary = item.get("summary", "").strip()
            if summary and len(summary) > 30:
                lines.append("")
                lines.append(f"   {summary}")
            lines += ["", "-" * 60, ""]

    lines += [
        "=" * 60,
        "資料來源：Google News（英文 EN/EU・繁體中文・簡體中文・韓文・日文・德文）",
        "涵蓋地區：歐洲（德/義/比）、亞洲（日/韓/台/中）、中東、美洲",
        "※ 韓文・日文・德文標題可點擊連結後使用翻譯工具閱讀。",
        "※ 付費媒體文章僅提供節錄摘要與連結。",
        "此郵件由 GitHub Actions 每天 08:05 台灣時間自動發送。",
    ]
    return "\n".join(lines)


def send_email(subject: str, body: str) -> bool:
    resp = requests.post(
        "https://api.resend.com/emails",
        headers={"Authorization": f"Bearer {RESEND_API_KEY}",
                 "Content-Type": "application/json"},
        json={"from": "橡膠情報 <onboarding@resend.dev>",
              "to": [TO_EMAIL],
              "subject": subject,
              "text": body},
        timeout=30,
    )
    print(f"Resend: {resp.status_code} {resp.text}")
    return resp.ok


def main():
    print(f"[{datetime.datetime.now().isoformat()}] Starting...")
    news_by_cat = {cat: [] for cat in LABELS}

    for cat, queries in SEARCHES.items():
        print(f"\n{LABELS[cat]}")
        for lang, q, days in queries:
            items = fetch_gnews(q, lang=lang, days=days)
            news_by_cat[cat].extend(items)
            print(f"  [{lang}] {q[:45]}: {len(items)} items")
            time.sleep(1.5)  # avoid 429 rate limit from Google News
        news_by_cat[cat] = deduplicate(news_by_cat[cat])
        print(f"  → {len(news_by_cat[cat])} unique")

    today = datetime.date.today().strftime("%Y/%m/%d")
    body = build_email(news_by_cat)

    # Preview first 30 lines
    print("\n── Email preview ──")
    for line in body.split("\n")[:30]:
        print(line)
    print("...")

    print("\nSending...")
    ok = send_email(f"📅 全球人造橡膠(PBR)產業情報 — {today}", body)
    print("✅ Done!" if ok else "❌ Failed")


if __name__ == "__main__":
    main()

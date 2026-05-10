from __future__ import annotations
import json

import re
from urllib.parse import urljoin

import pandas as pd
from bs4 import BeautifulSoup

from config import BASE_URL


DETAIL_TIME_PATTERN = re.compile(r"\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2}:\d{2}")
ARTICLE_LIST_PATTERN = re.compile(r"var article_list=(\{.*?\});", re.S)


def build_list_url(stock_code: str, page: int) -> str:
    if page == 1:
        return f"{BASE_URL}/list,{stock_code},f.html"
    return f"{BASE_URL}/list,{stock_code},f_{page}.html"


def build_legacy_list_url(stock_code: str, page: int) -> str:
    if page == 1:
        return f"{BASE_URL}/list,{stock_code},1,f.html"
    return f"{BASE_URL}/list,{stock_code},1,f_{page}.html"


def parse_list_page(html: str) -> list[dict[str, str]]:
    article_rows = parse_list_page_from_embedded_json(html)
    if article_rows:
        return article_rows

    soup = BeautifulSoup(html, "lxml")
    rows: list[dict[str, str]] = []
    seen_urls: set[str] = set()

    for anchor in soup.select("a[href*='news,']"):
        href = (anchor.get("href") or "").strip()
        title = anchor.get_text(strip=True)
        if not href or not title:
            continue

        full_url = urljoin(BASE_URL, href)
        if "/news," not in full_url:
            continue
        if full_url in seen_urls:
            continue

        seen_urls.add(full_url)
        rows.append(
            {
                "title": title,
                "post_url": full_url,
                "post_time": None,
            }
        )

    return rows


def parse_list_page_from_embedded_json(html: str) -> list[dict[str, str]]:
    match = ARTICLE_LIST_PATTERN.search(html)
    if not match:
        return []

    try:
        payload = json.loads(match.group(1))
    except json.JSONDecodeError:
        return []

    items = payload.get("re") or []
    rows: list[dict[str, str | None]] = []
    for item in items:
        post_id = item.get("post_id")
        title = (item.get("post_title") or "").strip()
        if not post_id or not title:
            continue

        stockbar_code = item.get("stockbar_code")
        post_url = urljoin(BASE_URL, f"/news,{stockbar_code},{post_id}.html")
        post_time = item.get("post_publish_time")
        rows.append(
            {
                "title": title,
                "post_url": post_url,
                "post_time": post_time,
            }
        )

    return rows


# -------- gubapost.eastmoney.com 讨论帖入口（分页稳定） ----------
def build_gubapost_url(stock_code: str, page: int) -> str:
    if page == 1:
        return f"https://gubapost.eastmoney.com/list,{stock_code}.html"
    return f"https://gubapost.eastmoney.com/list,{stock_code}_{page}.html"


def parse_gubapost_list(html: str, stock_code: str) -> list[dict[str, str]]:
    soup = BeautifulSoup(html, "lxml")
    rows: list[dict[str, str]] = []
    seen_urls: set[str] = set()

    def is_post_link(href: str) -> bool:
        return f"news,{stock_code}," in href

    for anchor in soup.find_all("a", href=True):
        href = anchor["href"]
        if not href or not is_post_link(href):
            continue
        title = anchor.get_text(strip=True)
        if not title:
            continue
        full_url = urljoin("https://guba.eastmoney.com", href)
        if full_url in seen_urls:
            continue
        seen_urls.add(full_url)
        rows.append(
            {
                "title": title,
                "post_url": full_url,
            }
        )
    return rows


def parse_detail_page(html: str) -> tuple[str | None, pd.Timestamp | None]:
    soup = BeautifulSoup(html, "lxml")
    text = soup.get_text("\n", strip=True)
    match = DETAIL_TIME_PATTERN.search(text)
    if not match:
        return extract_detail_title(soup), None

    post_time = pd.to_datetime(match.group(0), errors="coerce")
    if pd.isna(post_time):
        return extract_detail_title(soup), None

    return extract_detail_title(soup), post_time.floor("min")


def extract_detail_title(soup: BeautifulSoup) -> str | None:
    candidates = [
        soup.select_one("h1"),
        soup.select_one(".article-title"),
        soup.select_one(".zwtitle"),
        soup.select_one("#zwconttbt"),
    ]

    for node in candidates:
        if node:
            text = node.get_text(strip=True)
            if text:
                return text

    if soup.title:
        title = soup.title.get_text(strip=True)
        if "_" in title:
            title = title.split("_", 1)[0].strip()
        return title or None
    return None

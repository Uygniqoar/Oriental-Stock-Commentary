from __future__ import annotations

from pathlib import Path

import pandas as pd


BASE_URL = "https://guba.eastmoney.com"

STOCKS = {
    "002230": "科大讯飞",
    "300308": "中际旭创",
    "300502": "新易盛",
    "603019": "中科曙光",
    "002049": "紫光国微",
}

START_DATE = pd.Timestamp("2025-04-01 00:00")
END_DATE = pd.Timestamp("2026-05-08 23:59")

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "zh-CN,zh;q=0.9",
    "Referer": BASE_URL,
}

REQUEST_TIMEOUT = 20
MAX_RETRIES = 3
RETRY_BACKOFF_SECONDS = 1.5

LIST_PAGE_DELAY = 1.5
DETAIL_PAGE_DELAY = 0.8
MAX_PAGES_PER_STOCK = 1000
STOP_OLDER_PAGE_COUNT = 3

ROOT_DIR = Path(__file__).resolve().parent
OUTPUT_DIR = ROOT_DIR / "output"
LOG_DIR = ROOT_DIR / "logs"
CSV_NAME = "guba_ai_posts_20250401_20260508.csv"
XLSX_NAME = "guba_ai_posts_20250401_20260508.xlsx"
LOG_NAME = "crawl.log"

USE_GUBAPOST_FOR = set()

def ensure_directories() -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    LOG_DIR.mkdir(parents=True, exist_ok=True)

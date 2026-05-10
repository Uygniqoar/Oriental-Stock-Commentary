from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path

import pandas as pd
import requests
from bs4 import BeautifulSoup
from curl_cffi import requests as curl_requests
from playwright.sync_api import sync_playwright

from config import STOCKS


PAGE_SIZE = 80
MAX_PAGES = 800
STOP_OLDER_PAGES = 3
MAX_RETRIES_PER_PAGE = 4
MAX_PAGE_RECOVERY_ROUNDS = 6
EXCEL_CHECKPOINT_PAGES = 20
API_ARTICLE_LIST_PATH = "webarticlelist/api/Article/Articlelist"
API_SORT_TYPE = 0

ROOT = Path(__file__).resolve().parent
OUTPUT_DIR = ROOT / "output"
BROWSERS_DIR = ROOT / ".pw-browsers"
TEMP_DIR = ROOT / ".tmp"

ARTICLE_LIST_PATTERN = re.compile(r"var article_list=(\{.*?\});", re.S)


def slugify_stock_name(name: str) -> str:
    ascii_name = "".join(ch.lower() if ch.isascii() and ch.isalnum() else "_" for ch in name)
    ascii_name = re.sub(r"_+", "_", ascii_name).strip("_")
    return ascii_name or "stock"


def sanitize_text(value: str) -> str:
    value = (value or "").replace("\r", " ").replace("\n", " ").strip()
    value = re.sub(r"\s+", " ", value)
    return value


def build_url(stock_code: str, page: int) -> str:
    if page == 1:
        return f"https://guba.eastmoney.com/list,{stock_code},f.html"
    return f"https://guba.eastmoney.com/list,{stock_code},f_{page}.html"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="使用 Playwright 抓取东方财富股吧帖子")
    parser.add_argument("--stock-code", default="002049", help="股票代码，默认 002049。")
    parser.add_argument("--stock-name", default="", help="股票名称，默认按配置自动匹配。")
    parser.add_argument("--start-date", default="2025-04-01 00:00", help="起始时间，默认 2025-04-01 00:00。")
    parser.add_argument("--end-date", default="2026-05-08 23:59", help="结束时间，默认 2026-05-08 23:59。")
    parser.add_argument("--start-page", type=int, default=1, help="起始页码，默认 1。")
    parser.add_argument("--max-pages", type=int, default=MAX_PAGES, help=f"最多抓取页数，默认 {MAX_PAGES}。")
    parser.add_argument("--fresh-start", action="store_true", help="忽略已有导出文件，从头覆盖重跑。")
    return parser.parse_args()


def normalize_row(
    item: dict,
    page: int,
    stock_code: str,
    stock_name: str,
) -> dict | None:
    raw_time = item.get("post_publish_time")
    title = sanitize_text(item.get("post_title") or "")
    post_id = item.get("post_id")
    if not raw_time or not title or not post_id:
        return None

    post_time = pd.to_datetime(raw_time, errors="coerce")
    if pd.isna(post_time):
        return None
    post_time = post_time.floor("min")

    return {
        "stock_code": stock_code,
        "stock_name": stock_name,
        "title": title,
        "post_time": post_time,
        "post_url": f"https://guba.eastmoney.com/news,{stock_code},{post_id}.html",
        "source": "东方财富股吧",
        "list_page": page,
    }


def fetch_rows_from_payload(
    payload: dict | None,
    stock_code: str,
    stock_name: str,
    page: int,
    start_date: pd.Timestamp,
    end_date: pd.Timestamp,
) -> list[dict]:
    if not payload:
        return []

    items = payload.get("re") or []
    rows: list[dict] = []
    seen_urls: set[str] = set()
    for item in items:
        row = normalize_row(item, page, stock_code, stock_name)
        if not row:
            continue
        if not (start_date <= row["post_time"] <= end_date):
            rows.append(row)
            continue
        if row["post_url"] in seen_urls:
            continue
        seen_urls.add(row["post_url"])
        rows.append(row)
    return rows


def infer_timestamp_with_anchor(
    mmdd_hhmm: str,
    start_date: pd.Timestamp,
    end_date: pd.Timestamp,
) -> pd.Timestamp | None:
    mmdd_hhmm = (mmdd_hhmm or "").strip()
    if not re.fullmatch(r"\d{2}-\d{2}\s+\d{2}:\d{2}", mmdd_hhmm):
        return None

    candidates = []
    for year in {start_date.year, end_date.year}:
        candidate = pd.to_datetime(f"{year}-{mmdd_hhmm}", format="%Y-%m-%d %H:%M", errors="coerce")
        if pd.notna(candidate):
            candidates.append(candidate)

    valid = [item for item in candidates if start_date <= item <= end_date]
    if len(valid) == 1:
        return valid[0]
    if valid:
        return max(valid)
    return max(candidates) if candidates else None


def fetch_rows_from_html(
    html: str,
    stock_code: str,
    stock_name: str,
    page: int,
    start_date: pd.Timestamp,
    end_date: pd.Timestamp,
) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    rows: list[dict] = []
    seen_urls: set[str] = set()

    for tr in soup.select("table tr"):
        tds = tr.select("td")
        if len(tds) < 5:
            continue
        links = tr.select("a[href]")
        if not links:
            continue

        post_link = None
        title = ""
        for link in links:
            href = (link.get("href") or "").strip()
            if href.startswith(f"/news,{stock_code},"):
                post_link = f"https://guba.eastmoney.com{href}"
                title = sanitize_text(link.get_text(strip=True))
                break

        if not post_link or not title or post_link in seen_urls:
            continue

        raw_time = tds[-1].get_text(" ", strip=True)
        post_time = infer_timestamp_with_anchor(raw_time, start_date, end_date)
        if post_time is None:
            continue

        seen_urls.add(post_link)
        rows.append(
            {
                "stock_code": stock_code,
                "stock_name": stock_name,
                "title": title,
                "post_time": post_time.floor("min"),
                "post_url": post_link,
                "source": "东方财富股吧",
                "list_page": page,
            }
        )

    return rows


def fetch_payload_via_requests(url: str) -> tuple[dict | None, str]:
    response = requests.get(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
            "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
            "Accept-Language": "zh-CN,zh;q=0.9",
            "Referer": "https://guba.eastmoney.com/",
        },
        timeout=30,
    )
    response.raise_for_status()
    response.encoding = response.apparent_encoding or response.encoding
    match = ARTICLE_LIST_PATTERN.search(response.text)
    payload = json.loads(match.group(1)) if match else None
    return payload, response.text


def fetch_html_via_curl(url: str) -> str:
    response = curl_requests.get(
        url,
        impersonate="chrome124",
        headers={
            "Accept-Language": "zh-CN,zh;q=0.9",
            "Referer": "https://guba.eastmoney.com/",
        },
        timeout=30,
    )
    response.raise_for_status()
    return response.text


def fetch_payload_via_browser_api(page, stock_code: str, page_no: int) -> dict:
    result = page.evaluate(
        """async ({ stockCode, pageNo, apiPath, sortType }) => {
            const payload = new URLSearchParams({
                param: `code=${stockCode}&type=0&sorttype=${sortType}&p=${pageNo}&ps=80`,
                plat: "Web",
                path: apiPath,
                env: "2",
                origin: "",
                version: "2022",
                product: "Guba",
            });
            const response = await fetch(`/api/getData?code=${stockCode}&path=${apiPath}`, {
                method: "POST",
                credentials: "include",
                headers: { "Content-Type": "application/x-www-form-urlencoded" },
                body: payload.toString(),
            });
            return {
                status: response.status,
                text: await response.text(),
            };
        }""",
        {
            "stockCode": stock_code,
            "pageNo": page_no,
            "apiPath": API_ARTICLE_LIST_PATH,
            "sortType": API_SORT_TYPE,
        },
    )
    if result["status"] >= 400:
        raise RuntimeError(f"browser_api_http_{result['status']}")
    payload = json.loads(result["text"])
    if payload.get("rc") != 1:
        raise RuntimeError(f"browser_api_rc_{payload.get('rc')}: {payload.get('me')}")
    return payload


def export_rows(
    rows: list[dict],
    csv_path: Path,
    xlsx_path: Path,
    start_date: pd.Timestamp,
    end_date: pd.Timestamp,
    write_excel: bool = False,
) -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    if not rows:
        return

    df = pd.DataFrame(rows)
    df["title"] = df["title"].astype(str).map(sanitize_text)
    df["stock_code"] = df["stock_code"].astype(str).str.zfill(6)
    df = df.drop_duplicates(subset=["post_url"])
    df = df[(df["post_time"] >= start_date) & (df["post_time"] <= end_date)]
    df = df.sort_values(["post_time", "post_url"], ascending=[False, True]).reset_index(drop=True)
    df["post_time"] = df["post_time"].dt.strftime("%Y-%m-%d %H:%M")
    df.to_csv(csv_path, index=False, encoding="utf-8-sig")
    if write_excel:
        df.to_excel(xlsx_path, index=False)
    print(f"exported_rows={len(df)}")
    print(csv_path.name)
    if write_excel:
        print(xlsx_path.name)


def load_existing_rows(csv_path: Path) -> list[dict]:
    if not csv_path.exists():
        return []

    df = pd.read_csv(csv_path, dtype={"stock_code": str})
    if df.empty:
        return []

    df["stock_code"] = df["stock_code"].astype(str).str.zfill(6)
    df["title"] = df["title"].astype(str).map(sanitize_text)
    df["post_time"] = pd.to_datetime(df["post_time"], errors="coerce")
    df = df.dropna(subset=["post_time"])
    return df.to_dict("records")


def main() -> None:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

    args = parse_args()
    stock_code = str(args.stock_code).zfill(6)
    stock_name = args.stock_name or STOCKS.get(stock_code, stock_code)
    start_date = pd.Timestamp(args.start_date)
    end_date = pd.Timestamp(args.end_date)
    date_tag = f"{start_date.strftime('%Y%m%d')}_{end_date.strftime('%Y%m%d')}"
    csv_path = OUTPUT_DIR / f"{stock_code}_{slugify_stock_name(stock_name)}_{date_tag}.csv"
    xlsx_path = OUTPUT_DIR / f"{stock_code}_{slugify_stock_name(stock_name)}_{date_tag}.xlsx"

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    BROWSERS_DIR.mkdir(parents=True, exist_ok=True)
    TEMP_DIR.mkdir(parents=True, exist_ok=True)
    os.environ["PLAYWRIGHT_BROWSERS_PATH"] = str(BROWSERS_DIR)
    os.environ["TEMP"] = str(TEMP_DIR)
    os.environ["TMP"] = str(TEMP_DIR)
    os.environ["CHROME_LOG_FILE"] = str(TEMP_DIR / "chrome_debug.log")

    all_rows: list[dict] = [] if args.fresh_start else load_existing_rows(csv_path)
    older_pages = 0
    seen_page_signatures: set[tuple[str, ...]] = set()

    with sync_playwright() as playwright:
        def build_context():
            browser = playwright.chromium.launch(
                headless=True,
                args=[
                    "--disable-gpu",
                    "--disable-software-rasterizer",
                    "--disable-breakpad",
                    "--disable-crash-reporter",
                    "--disable-dev-shm-usage",
                    "--disable-logging",
                    "--no-default-browser-check",
                    "--no-first-run",
                ],
            )
            context = browser.new_context(ignore_https_errors=True)
            return browser, context

        def build_api_page(active_context, page_no: int = 1):
            api_page = active_context.new_page()
            api_page.goto(build_url(stock_code, page_no), wait_until="domcontentloaded", timeout=45000)
            api_page.wait_for_timeout(3000)
            return api_page

        browser, context = build_context()
        api_page = build_api_page(context, args.start_page)

        for page_no in range(args.start_page, args.start_page + args.max_pages):
            url = build_url(stock_code, page_no)
            html = None
            last_error = None
            payload = None
            page_rows: list[dict] = []

            try:
                payload = fetch_payload_via_browser_api(api_page, stock_code, page_no)
                page_rows = fetch_rows_from_payload(
                    payload,
                    stock_code,
                    stock_name,
                    page_no,
                    start_date,
                    end_date,
                )
                if page_rows:
                    print(f"page={page_no} fetched_by=browser_api")
            except Exception as exc:
                last_error = exc
                page_rows = []

            for round_no in range(1, MAX_PAGE_RECOVERY_ROUNDS + 1):
                if page_rows:
                    break
                html = None
                for attempt in range(1, MAX_RETRIES_PER_PAGE + 1):
                    try:
                        try:
                            api_page.close()
                        except Exception:
                            pass
                        api_page = build_api_page(context, page_no)
                        candidate_payload = fetch_payload_via_browser_api(api_page, stock_code, page_no)
                        candidate_rows = fetch_rows_from_payload(
                            candidate_payload,
                            stock_code,
                            stock_name,
                            page_no,
                            start_date,
                            end_date,
                        )
                        if not candidate_rows:
                            raise RuntimeError("browser_api_rows_missing")
                        payload = candidate_payload
                        page_rows = candidate_rows
                        break
                    except Exception as exc:
                        last_error = exc
                        print(f"page={page_no} round={round_no} attempt={attempt} error={exc}")

                if page_rows:
                    break

                export_rows(all_rows, csv_path, xlsx_path, start_date, end_date, write_excel=False)
                try:
                    context.close()
                except Exception:
                    pass
                try:
                    browser.close()
                except Exception:
                    pass
                print(f"page={page_no} restarting_browser_context round={round_no}")
                browser, context = build_context()
                api_page = build_api_page(context, page_no)

            if not page_rows:
                try:
                    html = fetch_html_via_curl(url)
                    page_rows = fetch_rows_from_html(
                        html,
                        stock_code,
                        stock_name,
                        page_no,
                        start_date,
                        end_date,
                    )
                    if page_rows:
                        print(f"page={page_no} recovered_by_curl_html")
                except Exception as curl_exc:
                    last_error = curl_exc
                    page_rows = []

            if not page_rows:
                try:
                    payload, response_text = fetch_payload_via_requests(url)
                    page_rows = fetch_rows_from_html(
                        response_text,
                        stock_code,
                        stock_name,
                        page_no,
                        start_date,
                        end_date,
                    )
                    if not page_rows:
                        raise RuntimeError("requests_table_rows_missing")
                    print(f"page={page_no} recovered_by_requests")
                except Exception as request_exc:
                    export_rows(all_rows, csv_path, xlsx_path, start_date, end_date, write_excel=True)
                    raise RuntimeError(
                        f"page={page_no} failed after all recovery rounds: {last_error}; "
                        f"requests_fallback={request_exc}"
                    )

            page_signature = tuple(row["post_url"] for row in page_rows[:10])
            if page_signature in seen_page_signatures:
                export_rows(all_rows, csv_path, xlsx_path, start_date, end_date, write_excel=True)
                raise RuntimeError(f"page={page_no} duplicate_page_signature")
            seen_page_signatures.add(page_signature)

            page_hits = 0
            page_older = 0
            for row in page_rows:
                post_time = row["post_time"]
                if start_date <= post_time <= end_date:
                    all_rows.append(row)
                    page_hits += 1
                elif post_time < start_date:
                    page_older += 1

            oldest_time = page_rows[-1]["post_time"].strftime("%Y-%m-%d %H:%M")
            newest_time = page_rows[0]["post_time"].strftime("%Y-%m-%d %H:%M")
            print(
                f"page={page_no} hits={page_hits} older={page_older} "
                f"newest={newest_time} oldest={oldest_time}"
            )

            export_rows(
                all_rows,
                csv_path,
                xlsx_path,
                start_date,
                end_date,
                write_excel=(page_no % EXCEL_CHECKPOINT_PAGES == 0),
            )

            if page_hits == 0 and page_older > 0:
                older_pages += 1
            else:
                older_pages = 0

            if older_pages >= STOP_OLDER_PAGES:
                print(f"stop_after_older_pages={older_pages}")
                break

        try:
            api_page.close()
        except Exception:
            pass
        export_rows(all_rows, csv_path, xlsx_path, start_date, end_date, write_excel=True)


if __name__ == "__main__":
    main()

from __future__ import annotations

import argparse
import logging
from pathlib import Path

import pandas as pd
from tqdm import tqdm

from cleaner import current_crawl_time, finalize_dataframe, in_target_range, normalize_record_time
from config import (
    CSV_NAME,
    END_DATE,
    LIST_PAGE_DELAY,
    LOG_DIR,
    LOG_NAME,
    MAX_PAGES_PER_STOCK,
    OUTPUT_DIR,
    START_DATE,
    STOP_OLDER_PAGE_COUNT,
    STOCKS,
    USE_GUBAPOST_FOR,
    XLSX_NAME,
    ensure_directories,
)
from crawler import HttpClient
from parser import (
    build_gubapost_url,
    build_legacy_list_url,
    build_list_url,
    parse_detail_page,
    parse_gubapost_list,
    parse_list_page,
)


LOGGER = logging.getLogger(__name__)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="东方财富股吧标题与发帖时间采集器")
    parser.add_argument(
        "--stocks",
        help="要抓取的股票代码，逗号分隔。默认抓取配置中的全部股票。",
    )
    parser.add_argument(
        "--max-pages",
        type=int,
        default=MAX_PAGES_PER_STOCK,
        help=f"每只股票最多抓取页数，默认 {MAX_PAGES_PER_STOCK}。",
    )
    parser.add_argument(
        "--start-page",
        type=int,
        default=1,
        help="起始页码，默认 1。用于分批采集时设定起始页。",
    )
    parser.add_argument(
        "--stop-older-pages",
        type=int,
        default=STOP_OLDER_PAGE_COUNT,
        help=f"连续多少页早于开始日期后停止，默认 {STOP_OLDER_PAGE_COUNT}。",
    )
    parser.add_argument(
        "--list-delay",
        type=float,
        default=LIST_PAGE_DELAY,
        help=f"列表页请求基础间隔秒数，默认 {LIST_PAGE_DELAY}。",
    )
    parser.add_argument(
        "--detail-delay",
        type=float,
        default=0.0,
        help="保留参数，当前版本默认直接使用列表页内嵌真实发帖时间。",
    )
    parser.add_argument(
        "--output-dir",
        default=str(OUTPUT_DIR),
        help="输出目录，默认使用项目 output 目录。",
    )
    return parser.parse_args()


def setup_logging() -> None:
    ensure_directories()
    log_path = LOG_DIR / LOG_NAME
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
        handlers=[
            logging.FileHandler(log_path, encoding="utf-8"),
            logging.StreamHandler(),
        ],
    )


def resolve_stocks(stock_arg: str | None) -> dict[str, str]:
    if not stock_arg:
        return STOCKS

    selected = {}
    for code in [item.strip() for item in stock_arg.split(",") if item.strip()]:
        if code not in STOCKS:
            LOGGER.warning("忽略未配置的股票代码: %s", code)
            continue
        selected[code] = STOCKS[code]
    return selected


def fetch_list_posts(
    client: HttpClient,
    stock_code: str,
    page: int,
    previous_signature: tuple[str, ...] | None = None,
) -> tuple[list[dict], str | None, str | None]:
    candidates: list[tuple[str, str, dict[str, str] | None]] = [
        ("guba", build_list_url(stock_code, page), None),
        ("guba-legacy", build_legacy_list_url(stock_code, page), None),
    ]

    if stock_code in USE_GUBAPOST_FOR:
        gubapost_home = build_gubapost_url(stock_code, 1)
        candidates.insert(
            0,
            (
                "gubapost",
                build_gubapost_url(stock_code, page),
                {
                    "Referer": gubapost_home,
                    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
                },
            ),
        )

    last_url = None
    for source_name, list_url, headers in candidates:
        last_url = list_url
        html = client.fetch_html(list_url, headers=headers)
        if not html:
            continue

        if source_name == "gubapost":
            posts = parse_gubapost_list(html, stock_code)
        else:
            posts = parse_list_page(html)

        if posts:
            signature = tuple(post["post_url"] for post in posts[:10])
            if previous_signature and signature == previous_signature:
                LOGGER.warning(
                    "股票 %s 第 %s 页列表入口 %s 返回了与上一页相同的数据，继续尝试其他入口",
                    stock_code,
                    page,
                    source_name,
                )
                continue
            return posts, source_name, list_url

    return [], None, last_url


def crawl_stock(
    client: HttpClient,
    stock_code: str,
    stock_name: str,
    max_pages: int,
    start_page: int,
    stop_older_pages: int,
    list_delay: float,
    detail_delay: float,
) -> list[dict]:
    result: list[dict] = []
    older_page_count = 0
    previous_signature: tuple[str, ...] | None = None

    page_iter = tqdm(
        range(start_page, start_page + max_pages),
        desc=f"{stock_name} {stock_code}",
        leave=False,
    )
    for page in page_iter:
        posts, source_name, list_url = fetch_list_posts(client, stock_code, page, previous_signature)
        if not posts:
            LOGGER.info("列表页为空，停止股票 %s 第 %s 页，最后尝试地址: %s", stock_code, page, list_url)
            break
        if source_name:
            LOGGER.info("股票 %s 第 %s 页使用列表入口: %s", stock_code, page, source_name)
        previous_signature = tuple(post["post_url"] for post in posts[:10])

        page_hit_count = 0
        page_older_count = 0

        for post in posts:
            post_time: pd.Timestamp | None = None
            raw_post_time = post.get("post_time")
            if raw_post_time:
                post_time = normalize_source_post_time(raw_post_time)
            else:
                extra_headers = {}
                if source_name == "gubapost":
                    extra_headers["Referer"] = build_gubapost_url(stock_code, 1)
                detail_html = client.fetch_html(post["post_url"], headers=extra_headers or None)
                if not detail_html:
                    continue
                detail_title, dt = parse_detail_page(detail_html)
                if dt is None:
                    continue
                post["title"] = detail_title or post["title"]
                post_time = dt.floor("min")

            if in_target_range(post_time):
                page_hit_count += 1
                result.append(
                    {
                        "stock_code": stock_code,
                        "stock_name": stock_name,
                        "title": post["title"],
                        "post_time": normalize_record_time(post_time),
                        "post_url": post["post_url"],
                        "source": "东方财富股吧",
                        "list_page": page,
                        "crawl_time": current_crawl_time(),
                    }
                )
            elif post_time < START_DATE:
                page_older_count += 1

        if page_hit_count == 0 and page_older_count > 0:
            older_page_count += 1
        else:
            older_page_count = 0

        LOGGER.info(
            "股票 %s 第 %s 页: 命中 %s 条, 早于起始时间 %s 条",
            stock_code,
            page,
            page_hit_count,
            page_older_count,
        )

        if older_page_count >= stop_older_pages:
            LOGGER.info(
                "股票 %s 连续 %s 页早于起始日期，停止翻页",
                stock_code,
                stop_older_pages,
            )
            break

        client.sleep_with_jitter(list_delay)

    return result


def export_results(rows: list[dict], output_dir: Path) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    df = finalize_dataframe(rows)
    if df.empty:
        LOGGER.warning(
            "没有采集到符合条件的数据，目标区间为 %s 至 %s",
            START_DATE,
            END_DATE,
        )
        return

    csv_path = output_dir / CSV_NAME
    xlsx_path = output_dir / XLSX_NAME
    df.to_csv(csv_path, index=False, encoding="utf-8-sig")
    df.to_excel(xlsx_path, index=False)

    LOGGER.info("导出完成，CSV: %s", csv_path)
    LOGGER.info("导出完成，Excel: %s", xlsx_path)
    LOGGER.info("共采集 %s 条数据", len(df))


def normalize_source_post_time(raw_post_time: str) -> pd.Timestamp | None:
    post_time = pd.to_datetime(raw_post_time, errors="coerce")
    if pd.isna(post_time):
        return None
    return post_time.floor("min")


def main() -> None:
    args = parse_args()
    setup_logging()

    selected_stocks = resolve_stocks(args.stocks)
    if not selected_stocks:
        LOGGER.error("没有可抓取的股票代码，请检查 --stocks 参数。")
        return

    client = HttpClient()
    all_rows: list[dict] = []

    LOGGER.info(
        "开始抓取，共 %s 只股票，时间范围 %s 至 %s",
        len(selected_stocks),
        START_DATE,
        END_DATE,
    )

    for stock_code, stock_name in selected_stocks.items():
        rows = crawl_stock(
            client=client,
            stock_code=stock_code,
            stock_name=stock_name,
            max_pages=args.max_pages,
            start_page=args.start_page,
            stop_older_pages=args.stop_older_pages,
            list_delay=args.list_delay,
            detail_delay=args.detail_delay,
        )
        all_rows.extend(rows)
        LOGGER.info("股票 %s 抓取完成，累计命中 %s 条", stock_code, len(rows))

    export_results(all_rows, Path(args.output_dir))


if __name__ == "__main__":
    main()

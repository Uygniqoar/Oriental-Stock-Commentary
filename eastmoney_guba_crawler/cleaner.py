from __future__ import annotations

from datetime import datetime

import pandas as pd

from config import END_DATE, START_DATE


def in_target_range(post_time: pd.Timestamp) -> bool:
    return START_DATE <= post_time <= END_DATE


def normalize_record_time(post_time: pd.Timestamp) -> str:
    return post_time.floor("min").strftime("%Y-%m-%d %H:%M")


def current_crawl_time() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def finalize_dataframe(rows: list[dict]) -> pd.DataFrame:
    df = pd.DataFrame(rows)
    if df.empty:
        return df

    df["post_time_dt"] = pd.to_datetime(df["post_time"], errors="coerce")
    df = df.dropna(subset=["post_time_dt"])
    df = df[
        (df["post_time_dt"] >= START_DATE) &
        (df["post_time_dt"] <= END_DATE)
    ]
    df = df.drop_duplicates(subset=["stock_code", "title", "post_time", "post_url"])
    df = df.sort_values(["stock_code", "post_time_dt"], ascending=[True, False])
    return df.drop(columns=["post_time_dt"])

from __future__ import annotations

import logging
import random
import time
from typing import Optional

import requests

from config import HEADERS, MAX_RETRIES, REQUEST_TIMEOUT, RETRY_BACKOFF_SECONDS


LOGGER = logging.getLogger(__name__)


class HttpClient:
    def __init__(
        self,
        timeout: int = REQUEST_TIMEOUT,
        max_retries: int = MAX_RETRIES,
        backoff_seconds: float = RETRY_BACKOFF_SECONDS,
        headers: Optional[dict[str, str]] = None,
    ) -> None:
        self.timeout = timeout
        self.max_retries = max_retries
        self.backoff_seconds = backoff_seconds
        self.session = requests.Session()
        # 避免继承本机代理配置导致偶发的代理握手失败。
        self.session.trust_env = False
        self.session.headers.update(headers or HEADERS)

    def fetch_html(self, url: str, headers: Optional[dict[str, str]] = None) -> str | None:
        for attempt in range(1, self.max_retries + 1):
            try:
                response = self.session.get(url, timeout=self.timeout, headers=headers)
                response.raise_for_status()
                response.encoding = response.apparent_encoding or response.encoding
                return response.text
            except requests.RequestException as exc:
                LOGGER.warning(
                    "请求失败，第 %s/%s 次重试: %s | %s",
                    attempt,
                    self.max_retries,
                    url,
                    exc,
                )
                if attempt >= self.max_retries:
                    return None
                time.sleep(self.backoff_seconds * attempt)
        return None

    @staticmethod
    def sleep_with_jitter(base_delay: float, ratio: float = 0.35) -> None:
        lower = max(0.0, base_delay * (1 - ratio))
        upper = base_delay * (1 + ratio)
        time.sleep(random.uniform(lower, upper))

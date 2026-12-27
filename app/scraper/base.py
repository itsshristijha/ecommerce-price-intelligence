import time
import logging
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Optional

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

logger = logging.getLogger(__name__)


@dataclass
class ScrapedProduct:
    name: str
    url: str
    source: str
    price: float
    currency: str = "USD"
    sku: Optional[str] = None
    category: Optional[str] = None
    image_url: Optional[str] = None
    availability: Optional[str] = None


@dataclass
class ScrapeResult:
    source: str
    url: str
    status: str
    products: list[ScrapedProduct] = field(default_factory=list)
    message: Optional[str] = None
    duration_ms: int = 0


class BaseScraper(ABC):
    SOURCE_NAME: str = "unknown"

    def __init__(self, timeout: int = 15, max_retries: int = 3):
        self.timeout = timeout
        self.session = requests.Session()
        retry = Retry(
            total=max_retries,
            backoff_factor=1,
            status_forcelist=[429, 500, 502, 503, 504],
        )
        self.session.mount("https://", HTTPAdapter(max_retries=retry))
        self.session.mount("http://", HTTPAdapter(max_retries=retry))
        self.session.headers.update({
            "User-Agent": "PriceIntelBot/1.0 (educational project)",
            "Accept": "text/html,application/xhtml+xml",
            "Accept-Language": "en-US,en;q=0.9",
        })

    def fetch(self, url: str) -> str:
        resp = self.session.get(url, timeout=self.timeout)
        resp.raise_for_status()
        return resp.text

    def scrape(self, url: str) -> ScrapeResult:
        start = time.time()
        try:
            products = self.parse(url)
            duration = int((time.time() - start) * 1000)
            return ScrapeResult(
                source=self.SOURCE_NAME,
                url=url,
                status="success",
                products=products,
                duration_ms=duration,
            )
        except Exception as e:
            duration = int((time.time() - start) * 1000)
            logger.exception("Scrape failed for %s", url)
            return ScrapeResult(
                source=self.SOURCE_NAME,
                url=url,
                status="error",
                message=str(e),
                duration_ms=duration,
            )

    @abstractmethod
    def parse(self, url: str) -> list[ScrapedProduct]:
        ...

"""Scraper for quotes.toscrape.com — demonstrates a different site structure."""

from urllib.parse import urljoin

from bs4 import BeautifulSoup

from .base import BaseScraper, ScrapedProduct


class QuotesScraper(BaseScraper):
    """
    Treats quotes as 'products' for demo purposes.
    Price is derived from tag count (a stand-in for value).
    """
    SOURCE_NAME = "quotes_toscrape"
    BASE_URL = "https://quotes.toscrape.com"

    def parse(self, url: str) -> list[ScrapedProduct]:
        products: list[ScrapedProduct] = []
        page_url = url

        while page_url:
            html = self.fetch(page_url)
            soup = BeautifulSoup(html, "lxml")

            for quote in soup.select("div.quote"):
                text_tag = quote.select_one("span.text")
                author_tag = quote.select_one("small.author")
                tags = [t.text for t in quote.select("a.tag")]

                if not text_tag or not author_tag:
                    continue

                name = f"{author_tag.text.strip()} — {text_tag.text.strip()[:60]}"
                price = float(len(tags))

                products.append(ScrapedProduct(
                    name=name,
                    url=page_url,
                    source=self.SOURCE_NAME,
                    price=price,
                    currency="tags",
                    category=tags[0] if tags else None,
                    availability="available",
                ))

            next_btn = soup.select_one("li.next a")
            page_url = urljoin(page_url, next_btn["href"]) if next_btn else None

        return products

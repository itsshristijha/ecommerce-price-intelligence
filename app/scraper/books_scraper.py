"""Scraper for books.toscrape.com — a legal, public test scraping site."""

import re
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from .base import BaseScraper, ScrapedProduct

RATING_MAP = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5}


class BooksScraper(BaseScraper):
    SOURCE_NAME = "books_toscrape"
    BASE_URL = "https://books.toscrape.com"

    def parse(self, url: str) -> list[ScrapedProduct]:
        products: list[ScrapedProduct] = []
        page_url = url

        while page_url:
            html = self.fetch(page_url)
            soup = BeautifulSoup(html, "lxml")

            for article in soup.select("article.product_pod"):
                title_tag = article.select_one("h3 a")
                price_tag = article.select_one(".price_color")
                img_tag = article.select_one("img")
                avail_tag = article.select_one(".availability")

                if not title_tag or not price_tag:
                    continue

                name = title_tag.get("title", title_tag.text.strip())
                price_text = price_tag.text.strip()
                price = float(re.sub(r"[^\d.]", "", price_text))
                detail_url = urljoin(page_url, title_tag["href"])
                image_url = urljoin(page_url, img_tag["src"]) if img_tag else None
                availability = avail_tag.text.strip() if avail_tag else None

                rating_tag = article.select_one("p.star-rating")
                category = None
                if rating_tag:
                    for cls in rating_tag.get("class", []):
                        if cls.lower() in RATING_MAP:
                            category = f"{RATING_MAP[cls.lower()]}-star"
                            break

                products.append(ScrapedProduct(
                    name=name,
                    url=detail_url,
                    source=self.SOURCE_NAME,
                    price=price,
                    currency="GBP",
                    category=category,
                    image_url=image_url,
                    availability=availability,
                ))

            next_btn = soup.select_one("li.next a")
            page_url = urljoin(page_url, next_btn["href"]) if next_btn else None

        return products


class BooksDetailScraper(BaseScraper):
    """Scrapes a single book's detail page for richer data."""
    SOURCE_NAME = "books_toscrape"

    def parse(self, url: str) -> list[ScrapedProduct]:
        html = self.fetch(url)
        soup = BeautifulSoup(html, "lxml")

        name = soup.select_one("h1")
        price_tag = soup.select_one("p.price_color")
        if not name or not price_tag:
            return []

        price = float(re.sub(r"[^\d.]", "", price_tag.text.strip()))
        img = soup.select_one("#product_gallery img")
        image_url = urljoin(url, img["src"]) if img else None

        breadcrumb = soup.select("ul.breadcrumb li")
        category = breadcrumb[2].text.strip() if len(breadcrumb) > 2 else None

        avail = soup.select_one("p.availability")
        availability = avail.text.strip() if avail else None

        upc_row = soup.select_one("table tr:first-child td")
        sku = upc_row.text.strip() if upc_row else None

        return [ScrapedProduct(
            name=name.text.strip(),
            url=url,
            source=self.SOURCE_NAME,
            price=price,
            currency="GBP",
            sku=sku,
            category=category,
            image_url=image_url,
            availability=availability,
        )]

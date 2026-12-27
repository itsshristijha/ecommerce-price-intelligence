"""Processing pipeline: validation, deduplication, and database persistence."""

import logging
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.models.database import Product, PriceRecord, ScrapeLog
from app.scraper.base import ScrapeResult, ScrapedProduct

logger = logging.getLogger(__name__)


def validate_product(product: ScrapedProduct) -> bool:
    if not product.name or not product.name.strip():
        return False
    if product.price < 0:
        return False
    if not product.url:
        return False
    return True


def upsert_product(db: Session, product: ScrapedProduct) -> Product:
    existing = (
        db.query(Product)
        .filter(Product.url == product.url, Product.source == product.source)
        .first()
    )

    if existing:
        existing.name = product.name
        existing.sku = product.sku or existing.sku
        existing.category = product.category or existing.category
        existing.image_url = product.image_url or existing.image_url
        existing.updated_at = datetime.now(timezone.utc)
        db.flush()
        return existing

    new_product = Product(
        name=product.name,
        url=product.url,
        source=product.source,
        sku=product.sku,
        category=product.category,
        image_url=product.image_url,
    )
    db.add(new_product)
    db.flush()
    return new_product


def is_duplicate_price(db: Session, product_id: int, price: float) -> bool:
    latest = (
        db.query(PriceRecord)
        .filter(PriceRecord.product_id == product_id)
        .order_by(PriceRecord.scraped_at.desc())
        .first()
    )
    return latest is not None and latest.price == price


def process_result(db: Session, result: ScrapeResult) -> dict:
    db.add(ScrapeLog(
        source=result.source,
        url=result.url,
        status=result.status,
        message=result.message,
        duration_ms=result.duration_ms,
    ))

    stats = {"total": len(result.products), "valid": 0, "new_prices": 0, "duplicates": 0}

    for scraped in result.products:
        if not validate_product(scraped):
            continue
        stats["valid"] += 1

        product = upsert_product(db, scraped)

        if is_duplicate_price(db, product.id, scraped.price):
            stats["duplicates"] += 1
            continue

        db.add(PriceRecord(
            product_id=product.id,
            price=scraped.price,
            currency=scraped.currency,
            availability=scraped.availability,
        ))
        stats["new_prices"] += 1

    db.commit()
    logger.info("Processed %s: %s", result.source, stats)
    return stats

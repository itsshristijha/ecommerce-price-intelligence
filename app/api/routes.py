from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models.database import Product, PriceRecord, ScrapeLog, get_db

router = APIRouter(prefix="/api")


@router.get("/products")
def list_products(
    source: Optional[str] = None,
    category: Optional[str] = None,
    search: Optional[str] = None,
    limit: int = Query(50, le=200),
    offset: int = 0,
    db: Session = Depends(get_db),
):
    q = db.query(Product)
    if source:
        q = q.filter(Product.source == source)
    if category:
        q = q.filter(Product.category == category)
    if search:
        q = q.filter(Product.name.ilike(f"%{search}%"))

    total = q.count()
    products = q.order_by(Product.updated_at.desc()).offset(offset).limit(limit).all()

    results = []
    for p in products:
        latest_price = (
            db.query(PriceRecord)
            .filter(PriceRecord.product_id == p.id)
            .order_by(PriceRecord.scraped_at.desc())
            .first()
        )
        results.append({
            "id": p.id,
            "name": p.name,
            "url": p.url,
            "source": p.source,
            "sku": p.sku,
            "category": p.category,
            "image_url": p.image_url,
            "current_price": latest_price.price if latest_price else None,
            "currency": latest_price.currency if latest_price else None,
            "availability": latest_price.availability if latest_price else None,
            "last_updated": p.updated_at.isoformat() if p.updated_at else None,
        })

    return {"total": total, "products": results}


@router.get("/products/{product_id}")
def get_product(product_id: int, db: Session = Depends(get_db)):
    product = db.query(Product).filter(Product.id == product_id).first()
    if not product:
        return {"error": "Product not found"}
    return {
        "id": product.id,
        "name": product.name,
        "url": product.url,
        "source": product.source,
        "sku": product.sku,
        "category": product.category,
        "image_url": product.image_url,
    }


@router.get("/products/{product_id}/prices")
def get_price_history(
    product_id: int,
    days: int = Query(30, le=365),
    db: Session = Depends(get_db),
):
    since = datetime.now(timezone.utc) - timedelta(days=days)
    records = (
        db.query(PriceRecord)
        .filter(PriceRecord.product_id == product_id, PriceRecord.scraped_at >= since)
        .order_by(PriceRecord.scraped_at.asc())
        .all()
    )
    prices = [
        {"price": r.price, "currency": r.currency, "scraped_at": r.scraped_at.isoformat()}
        for r in records
    ]

    if prices:
        values = [r.price for r in records]
        stats = {
            "min": min(values),
            "max": max(values),
            "avg": round(sum(values) / len(values), 2),
            "current": values[-1],
            "change": round(values[-1] - values[0], 2) if len(values) > 1 else 0,
        }
    else:
        stats = {}

    return {"product_id": product_id, "days": days, "stats": stats, "prices": prices}


@router.get("/stats")
def get_stats(db: Session = Depends(get_db)):
    total_products = db.query(func.count(Product.id)).scalar()
    total_prices = db.query(func.count(PriceRecord.id)).scalar()
    sources = db.query(Product.source, func.count(Product.id)).group_by(Product.source).all()

    recent_logs = (
        db.query(ScrapeLog)
        .order_by(ScrapeLog.created_at.desc())
        .limit(10)
        .all()
    )

    return {
        "total_products": total_products,
        "total_price_records": total_prices,
        "sources": {s: c for s, c in sources},
        "recent_scrapes": [
            {
                "source": log.source,
                "status": log.status,
                "message": log.message,
                "duration_ms": log.duration_ms,
                "created_at": log.created_at.isoformat() if log.created_at else None,
            }
            for log in recent_logs
        ],
    }


@router.post("/scrape")
def trigger_scrape(db: Session = Depends(get_db)):
    from app.scraper.books_scraper import BooksScraper
    from app.pipeline.processor import process_result

    scraper = BooksScraper()
    result = scraper.scrape("https://books.toscrape.com/catalogue/page-1.html")
    stats = process_result(db, result)
    return {"status": "completed", "stats": stats}


@router.get("/price-drops")
def get_price_drops(
    threshold: float = Query(0.0, description="Min price drop amount"),
    db: Session = Depends(get_db),
):
    """Find products whose latest price is lower than their previous price."""
    from sqlalchemy import text

    query = text("""
        SELECT p.id, p.name, p.source, p.url,
               prev.price as previous_price,
               curr.price as current_price,
               prev.price - curr.price as drop_amount
        FROM products p
        JOIN price_records curr ON curr.product_id = p.id
        JOIN price_records prev ON prev.product_id = p.id
        WHERE curr.id = (
            SELECT id FROM price_records
            WHERE product_id = p.id ORDER BY scraped_at DESC LIMIT 1
        )
        AND prev.id = (
            SELECT id FROM price_records
            WHERE product_id = p.id ORDER BY scraped_at DESC LIMIT 1 OFFSET 1
        )
        AND prev.price > curr.price
        AND (prev.price - curr.price) >= :threshold
        ORDER BY drop_amount DESC
        LIMIT 50
    """)

    rows = db.execute(query, {"threshold": threshold}).fetchall()
    return {
        "drops": [
            {
                "product_id": r[0],
                "name": r[1],
                "source": r[2],
                "url": r[3],
                "previous_price": r[4],
                "current_price": r[5],
                "drop_amount": round(r[6], 2),
            }
            for r in rows
        ]
    }

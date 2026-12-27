"""Scheduled scraping using APScheduler."""

import logging

from apscheduler.schedulers.background import BackgroundScheduler

from app.models.database import SessionLocal
from app.scraper.books_scraper import BooksScraper
from app.pipeline.processor import process_result

logger = logging.getLogger(__name__)

scheduler = BackgroundScheduler()


def scheduled_scrape():
    logger.info("Starting scheduled scrape...")
    db = SessionLocal()
    try:
        scraper = BooksScraper()
        result = scraper.scrape("https://books.toscrape.com/catalogue/page-1.html")
        stats = process_result(db, result)
        logger.info("Scheduled scrape complete: %s", stats)
    except Exception:
        logger.exception("Scheduled scrape failed")
    finally:
        db.close()


def start_scheduler():
    scheduler.add_job(scheduled_scrape, "interval", hours=6, id="books_scrape", replace_existing=True)
    scheduler.start()
    logger.info("Scheduler started — scraping every 6 hours")

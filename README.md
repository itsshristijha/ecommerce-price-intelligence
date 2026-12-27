# E-Commerce Price Intelligence Scraper

A full-stack price tracking and competitive intelligence system that scrapes product prices from e-commerce websites, detects price changes, and visualizes historical trends through a web dashboard and REST API.

**Live Demo:** [https://ecommerce-price-intelligence.vercel.app](https://ecommerce-price-intelligence.vercel.app)

---

## System Architecture

```
┌─────────────────────────────────────────────────────────────────────┐
│                        PRICE INTELLIGENCE SYSTEM                    │
├─────────────────────────────────────────────────────────────────────┤
│                                                                     │
│  ┌──────────────────────┐       ┌──────────────────────────────┐   │
│  │   DATA SOURCES        │       │   SCRAPER ENGINE              │   │
│  │                       │       │                               │   │
│  │  books.toscrape.com  ─┼──────▶│  BaseScraper (ABC)            │   │
│  │  quotes.toscrape.com ─┼──────▶│  ├─ Session with retry (3x)  │   │
│  │  (extensible to any  │       │  ├─ Exponential backoff       │   │
│  │   public site)        │       │  ├─ Timeout handling (15s)    │   │
│  └──────────────────────┘       │  └─ Auto-pagination           │   │
│                                  └──────────┬───────────────────┘   │
│                                             │                       │
│                                             ▼                       │
│                          ┌──────────────────────────────┐           │
│                          │   PROCESSING PIPELINE         │           │
│                          │                               │           │
│                          │  1. Validation                │           │
│                          │     └─ Name, price, URL check │           │
│                          │  2. Deduplication             │           │
│                          │     └─ Skip unchanged prices  │           │
│                          │  3. Upsert                    │           │
│                          │     └─ Create or update product│          │
│                          │  4. Logging                   │           │
│                          │     └─ ScrapeLog per run      │           │
│                          └──────────┬───────────────────┘           │
│                                     │                               │
│                                     ▼                               │
│  ┌──────────────────────────────────────────────────────────────┐   │
│  │                     SQLite DATABASE                           │   │
│  │                                                               │   │
│  │  ┌─────────────┐  ┌────────────────┐  ┌─────────────────┐   │   │
│  │  │  products    │  │  price_records  │  │  scrape_logs    │   │   │
│  │  │             │  │                │  │                 │   │   │
│  │  │  id         │  │  id            │  │  id             │   │   │
│  │  │  name       │◀─│  product_id    │  │  source         │   │   │
│  │  │  url        │  │  price         │  │  url            │   │   │
│  │  │  source     │  │  currency      │  │  status         │   │   │
│  │  │  sku        │  │  availability  │  │  message        │   │   │
│  │  │  category   │  │  scraped_at    │  │  duration_ms    │   │   │
│  │  │  image_url  │  └────────────────┘  │  created_at     │   │   │
│  │  │  created_at │                      └─────────────────┘   │   │
│  │  │  updated_at │                                             │   │
│  │  └─────────────┘                                             │   │
│  └──────────────────────────────────────────────────────────────┘   │
│                                     │                               │
│                    ┌────────────────┼────────────────┐              │
│                    ▼                ▼                ▼              │
│  ┌──────────────────┐  ┌──────────────────┐  ┌──────────────┐     │
│  │  FastAPI REST API │  │  Web Dashboard    │  │  Scheduler   │     │
│  │                   │  │                   │  │              │     │
│  │  GET /api/products│  │  / (dashboard)    │  │  APScheduler │     │
│  │  GET /api/stats   │  │  /product/{id}    │  │  Every 6hrs  │     │
│  │  GET /api/prices  │  │  Chart.js graphs  │  │  Auto-scrape │     │
│  │  GET /api/drops   │  │  Price history    │  │              │     │
│  │  POST /api/scrape │  │  One-click scrape │  │              │     │
│  └──────────────────┘  └──────────────────┘  └──────────────┘     │
│                                                                     │
└─────────────────────────────────────────────────────────────────────┘
```

---

## Features

| Feature | Description |
|---|---|
| **Multi-source scraping** | Pluggable scraper architecture — add new sites by extending `BaseScraper` |
| **Auto-pagination** | Follows "next page" links to scrape entire catalogs |
| **Retry & backoff** | 3 retries with exponential backoff on 429/5xx errors |
| **Timeout handling** | 15-second request timeout prevents hanging |
| **Duplicate detection** | Skips recording prices that haven't changed since last scrape |
| **Data validation** | Validates product name, price (non-negative), and URL before storing |
| **Scheduled scraping** | APScheduler runs scrapes every 6 hours automatically |
| **Price drop detection** | API endpoint finds products whose price decreased |
| **Historical tracking** | Every price change is recorded with timestamp |
| **REST API** | Full JSON API with filtering, search, and pagination |
| **Web dashboard** | Clean UI with product table, stats cards, and one-click scraping |
| **Price charts** | Chart.js line graphs showing price history per product |
| **Scrape logging** | Every scrape run is logged with status, duration, and error details |

---

## Tech Stack

- **Backend:** Python 3.10+, FastAPI, SQLAlchemy, SQLite
- **Scraping:** Requests, BeautifulSoup4, lxml
- **Scheduling:** APScheduler
- **Frontend:** Jinja2 templates, Chart.js, vanilla CSS
- **Deployment:** Vercel (serverless Python)

---

## Project Structure

```
├── api/
│   └── index.py                  # Vercel serverless entry point
├── app/
│   ├── main.py                   # FastAPI app + HTML routes
│   ├── scheduler.py              # Scheduled scraping (every 6 hours)
│   ├── models/
│   │   └── database.py           # SQLAlchemy models (Product, PriceRecord, ScrapeLog)
│   ├── scraper/
│   │   ├── base.py               # Abstract BaseScraper with retry + timeout
│   │   ├── books_scraper.py      # books.toscrape.com scraper with pagination
│   │   └── quotes_scraper.py     # quotes.toscrape.com scraper (2nd source)
│   ├── pipeline/
│   │   └── processor.py          # Validation, deduplication, DB persistence
│   ├── api/
│   │   └── routes.py             # REST API endpoints
│   └── templates/
│       ├── dashboard.html        # Main dashboard
│       ├── product_detail.html   # Product page with price chart
│       └── static/
│           └── style.css         # Styling
├── requirements.txt
├── vercel.json                   # Vercel deployment config
└── README.md
```

---

## Getting Started

### Prerequisites

- Python 3.10+
- pip

### Installation

```bash
git clone https://github.com/itsshristijha/ecommerce-price-intelligence.git
cd ecommerce-price-intelligence
pip install -r requirements.txt
```

### Run locally

```bash
uvicorn app.main:app --reload
```

Open [http://localhost:8000](http://localhost:8000) for the dashboard.

### Run your first scrape

Click **"Run Scraper Now"** on the dashboard, or hit the API:

```bash
curl -X POST http://localhost:8000/api/scrape
```

---

## API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/api/products` | List products (filter by `source`, `category`, `search`) |
| `GET` | `/api/products/{id}` | Get product details |
| `GET` | `/api/products/{id}/prices` | Price history with min/max/avg stats |
| `GET` | `/api/stats` | Dashboard stats + recent scrape logs |
| `GET` | `/api/price-drops` | Products with recent price decreases |
| `POST` | `/api/scrape` | Trigger a manual scrape |
| `GET` | `/docs` | Interactive Swagger API docs |

---

## Adding a New Scraper

Extend `BaseScraper` and implement the `parse` method:

```python
from app.scraper.base import BaseScraper, ScrapedProduct

class MyScraper(BaseScraper):
    SOURCE_NAME = "my_store"

    def parse(self, url: str) -> list[ScrapedProduct]:
        html = self.fetch(url)
        # Parse with BeautifulSoup and return ScrapedProduct list
        ...
```

---

## License

This project is for educational purposes.

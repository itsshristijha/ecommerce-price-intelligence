import logging

from fastapi import FastAPI, Request, Depends
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session

from app.models.database import init_db, get_db, Product, PriceRecord
from app.api.routes import router as api_router
from app.scheduler import start_scheduler

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")

app = FastAPI(title="Price Intelligence Scraper", version="1.0.0")
app.include_router(api_router)

templates = Jinja2Templates(directory="app/templates")
app.mount("/static", StaticFiles(directory="app/templates/static"), name="static")


@app.on_event("startup")
def on_startup():
    init_db()
    start_scheduler()


@app.get("/", response_class=HTMLResponse)
def dashboard(request: Request, db: Session = Depends(get_db)):
    total_products = db.query(Product).count()
    total_prices = db.query(PriceRecord).count()

    products_with_prices = []
    products = db.query(Product).order_by(Product.updated_at.desc()).limit(50).all()
    for p in products:
        latest = (
            db.query(PriceRecord)
            .filter(PriceRecord.product_id == p.id)
            .order_by(PriceRecord.scraped_at.desc())
            .first()
        )
        price_count = db.query(PriceRecord).filter(PriceRecord.product_id == p.id).count()
        products_with_prices.append({
            "product": p,
            "price": latest,
            "price_count": price_count,
        })

    return templates.TemplateResponse("dashboard.html", {
        "request": request,
        "total_products": total_products,
        "total_prices": total_prices,
        "products": products_with_prices,
    })


@app.get("/product/{product_id}", response_class=HTMLResponse)
def product_detail(request: Request, product_id: int, db: Session = Depends(get_db)):
    product = db.query(Product).filter(Product.id == product_id).first()
    if not product:
        return HTMLResponse("<h1>Product not found</h1>", status_code=404)

    prices = (
        db.query(PriceRecord)
        .filter(PriceRecord.product_id == product_id)
        .order_by(PriceRecord.scraped_at.asc())
        .all()
    )

    return templates.TemplateResponse("product_detail.html", {
        "request": request,
        "product": product,
        "prices": prices,
    })

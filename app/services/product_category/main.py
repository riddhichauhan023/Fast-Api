from fastapi import FastAPI
from app.services.product_category.routes.product_category import router as product_category_router
from app.shared.database import db_lifespan

app = FastAPI(
    title="Product Category Microservice",
    version="1.0.0",
    lifespan=db_lifespan,
)

app.include_router(product_category_router)


@app.get("/health", tags=["Health"])
def health_check():
    return {"status": "ok", "service": "product_category"}

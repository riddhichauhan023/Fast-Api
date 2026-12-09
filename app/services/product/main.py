from fastapi import FastAPI
from app.services.product.routes.product import router as product_router
from app.shared.database import db_lifespan

app = FastAPI(
    title="Product Microservice",
    version="1.0.0",
    lifespan=db_lifespan,
)

app.include_router(product_router)


@app.get("/health", tags=["Health"])
def health_check():
    return {"status": "ok", "service": "product"}

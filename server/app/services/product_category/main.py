from fastapi import FastAPI
from server.app.shared.utils import configure_cors, configure_logging

configure_logging()

from server.app.services.product_category.routes.product_category import router as product_category_router
from server.app.shared.database import db_lifespan

app = FastAPI(
    title="Product Category Microservice",
    version="1.0.0",
    lifespan=db_lifespan,
)
configure_cors(app)

app.include_router(product_category_router)


@app.get("/health", tags=["Health"])
def health_check():
    return {"status": "ok", "service": "product_category"}

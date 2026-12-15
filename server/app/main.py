from fastapi import FastAPI
from server.app.services.auth.routes.auth import router as auth_router
from server.app.services.product.routes.product import router as product_router
from server.app.services.product_category.routes.product_category import router as product_category_router
from server.app.shared.database import db_lifespan
from server.app.shared.utils import configure_cors

app = FastAPI(
    title="E-Commerce Microservices API",
    version="1.0.0",
    lifespan=db_lifespan,
)
configure_cors(app)

app.include_router(auth_router)
app.include_router(product_category_router)
app.include_router(product_router)


@app.get("/health", tags=["Health"])
def health_check():
    return {"status": "ok", "service": "ecommerce_api"}

from fastapi import FastAPI
from server.app.shared.utils import configure_cors, configure_logging

configure_logging()

from server.app.services.auth.routes.auth import router as auth_router
from server.app.shared.config import settings
from server.app.shared.database import db_lifespan

app = FastAPI(
    title=settings.app_name,
    version="1.0.0",
    lifespan=db_lifespan,
)
configure_cors(app)

app.include_router(auth_router)


@app.get("/health", tags=["Health"])
def health_check():
    return {"status": "ok", "service": "auth"}

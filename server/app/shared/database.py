from contextlib import asynccontextmanager
from fastapi import FastAPI
from mongoengine import connect, disconnect
from mongoengine.connection import get_connection
from server.app.shared.config import settings


def connect_db() -> None:
    """Connect to MongoDB via MongoEngine if not already connected."""
    try:
        get_connection()
    except Exception:
        connect(
            db=settings.mongo_db,
            host=settings.resolved_mongo_uri,
            uuidRepresentation="standard",
        )


def disconnect_db() -> None:
    """Close the active MongoEngine connection."""
    disconnect()


@asynccontextmanager
async def db_lifespan(_: FastAPI):
    """Shared FastAPI lifespan that connects and disconnects MongoDB."""
    connect_db()
    try:
        yield
    finally:
        disconnect_db()

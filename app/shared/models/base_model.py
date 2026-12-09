from datetime import datetime, timezone
from mongoengine import BooleanField, DateTimeField, Document, ObjectIdField


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class BaseAuditDocument(Document):
    """Abstract MongoEngine document providing common active, soft-delete, and audit fields."""

    meta = {"abstract": True}

    is_active = BooleanField(default=True)
    created_by = ObjectIdField()
    updated_by = ObjectIdField()
    deleted_by = ObjectIdField()
    created_at = DateTimeField(default=utc_now)
    updated_at = DateTimeField(default=utc_now)
    deleted_at = DateTimeField()

    def audit_dict(self) -> dict:
        return {
            "is_active": self.is_active,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }

    def save(self, *args, **kwargs):
        self.updated_at = utc_now()
        if not self.updated_by:
            self.updated_by = self.created_by
        return super().save(*args, **kwargs)

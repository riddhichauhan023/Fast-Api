from datetime import datetime, timezone
import bcrypt
from mongoengine import BooleanField, DateTimeField, Document, EmailField, ObjectIdField, StringField


def _utc_now():
    return datetime.now(timezone.utc)


class User(Document):
    meta = {'collection': "users"}

    username = StringField(required=True, unique=True, max_length=256, index=True)
    email = EmailField(required=True, unique=True, index=True)
    name = StringField(max_length=255)
    password_hash = StringField(max_length=128, required=False)
    country = StringField(max_length=255)
    region = StringField(max_length=255)
    auth_provider = StringField(default="local", max_length=50)
    google_id = StringField(max_length=255, index=True)
    is_active = BooleanField(default=True)
    created_by = ObjectIdField()
    updated_by = ObjectIdField()
    deleted_by = ObjectIdField()
    last_login_at = DateTimeField()

    created_at = DateTimeField(default=_utc_now)
    updated_at = DateTimeField(default=_utc_now)
    deleted_at = DateTimeField()
    last_login_date = DateTimeField()

    def set_password(self, password: str) -> None:
        if password:
            password_bytes = password.encode('utf-8')
            salt = bcrypt.gensalt()
            hashed = bcrypt.hashpw(password_bytes, salt)
            self.password_hash = hashed.decode('utf-8')

    def check_password(self, password: str) -> bool:
        if not self.password_hash or not password:
            return False

        password_bytes = password.encode('utf-8')
        stored_hash = self.password_hash.encode('utf-8')
        return bcrypt.checkpw(password_bytes, stored_hash)

    def record_login(self) -> None:
        self.last_login_date = _utc_now()
        self.save()

    def to_dict(self) -> dict:
        return {
            "id": str(self.id),
            "username": self.username,
            "email": self.email,
            "name": self.name,
            "country": self.country,
            "region": self.region,
            "auth_provider": self.auth_provider,
            "is_active": self.is_active,
            "last_login_date": self.last_login_date.isoformat() if self.last_login_date else None,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }

    def save(self, *args, **kwargs):
        self.updated_at = _utc_now()
        if not self.updated_by:
            self.updated_by = self.created_by
        if not self.name:
            self.name = self.username
        return super(User, self).save(*args, **kwargs)



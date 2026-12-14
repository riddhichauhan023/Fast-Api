FROM python:3.12-slim

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

COPY requirement.txt .
RUN pip install --no-cache-dir -r requirement.txt

COPY server/app/__init__.py ./app/__init__.py
COPY server/app/shared ./app/shared
COPY server/app/services/__init__.py ./app/services/__init__.py
COPY server/app/services/auth ./app/services/auth

EXPOSE 8000

CMD ["sh", "-c", "uvicorn app.services.auth.main:app --host 0.0.0.0 --port ${PORT:-8000}"]

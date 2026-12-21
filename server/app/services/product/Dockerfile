FROM python:3.12-slim

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY server/__init__.py ./server/__init__.py
COPY server/app/__init__.py ./server/app/__init__.py
COPY server/app/shared ./server/app/shared
COPY server/app/services/__init__.py ./server/app/services/__init__.py
COPY server/app/services/product ./server/app/services/product

EXPOSE 8002

#CMD ["sh", "-c", "uvicorn server.app.services.product.main:app --host 0.0.0.0 --port ${PORT:-8002}"]
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8080}"]

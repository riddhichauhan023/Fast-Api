# Fast-Api Auth Microservice

FastAPI authentication microservice backed by MongoDB (MongoEngine) and JWT (`PyJWT`).

## Setup

1. Create/update `.env` from `.env.example` (already created at `.env` with template values):

   ```bash
   cp .env.example .env
   ```

2. Configure MongoDB credentials in `.env` (required when `mongod` has `authorization: enabled`):

   ```env
   MONGO_DB=ecommerce
   MONGO_HOST=localhost
   MONGO_PORT=27017
   MONGO_USER=auth_user
   MONGO_PASSWORD=your_db_password
   MONGO_AUTH_SOURCE=ecommerce
   JWT_SECRET_KEY=replace-with-a-strong-secret
   ```

   If you need to create a dedicated `readWrite` user in MongoDB for the shared `ecommerce` database:

   ```bash
   mongosh "mongodb://<admin_user>:<admin_password>@localhost:27017/admin"
   ```

   ```javascript
   use ecommerce
   db.createUser({
     user: "auth_user",
     pwd: "your_db_password",
     roles: [{ role: "readWrite", db: "ecommerce" }]
   })
   ```

## Run the Services

Each microservice runs independently against the shared `ecommerce` MongoDB database:

**Auth Service (`8000`)**:
```bash
../.venv/bin/uvicorn app.services.auth.main:app --host 0.0.0.0 --port 8000 --reload
```
- Swagger UI: `http://localhost:8000/docs`
- Endpoints: `GET /health`, `POST /auth/register`, `POST /auth/login`

**Product Category Service (`8001`)**:
```bash
../.venv/bin/uvicorn app.services.product_category.main:app --host 0.0.0.0 --port 8001 --reload
```
- Swagger UI: `http://localhost:8001/docs`
- Endpoints: `GET /health`, `POST /product-categories`, `GET /product-categories`, `GET /product-categories/{category_id}`, `PUT /product-categories/{category_id}`, `DELETE /product-categories/{category_id}`

**Product Service (`8002`)**:
```bash
../.venv/bin/uvicorn app.services.product.main:app --host 0.0.0.0 --port 8002 --reload
```
- Swagger UI: `http://localhost:8002/docs`
- Endpoints: `GET /health`, `POST /products`, `GET /products`, `GET /products/{product_id}`, `PUT /products/{product_id}`, `DELETE /products/{product_id}`

## Run with Docker Compose

Build and start MongoDB, all three FastAPI microservices, and the Nginx frontend:

```bash
docker compose up --build
```

- **Frontend UI**: `http://localhost:3000`
- **Auth API**: `http://localhost:8000/docs`
- **Product Category API**: `http://localhost:8001/docs`
- **Product API**: `http://localhost:8002/docs`

*(You can also serve `frontend/` locally without Docker via `python3 -m http.server 3000 --directory frontend` while running Uvicorn on ports `8000`–`8002`.)*

## Run Tests

```bash
PYTHONPATH=. ../.venv/bin/pytest -v tests/
```

# Footflow API

## Local setup
1. From this directory, create and activate a Python virtual environment.
2. Install dependencies: `pip install -r requirements.txt`.
3. Copy `.env.example` to `.env` and replace `JWT_SECRET_KEY` with a long random secret.
4. From the repository root, start PostgreSQL: `docker compose up -d db`.
5. From this directory, apply schema: `alembic upgrade head`.
6. Create the first administrator: `python -m scripts.create_admin`.
7. Start the API: `uvicorn app.main:app --reload`.

## Authentication
- `POST /api/v1/auth/login` — JSON email/password; returns a bearer access token.
- `GET /api/v1/auth/me` — current authenticated account.

## Buyers
- `POST /api/v1/buyers` — admin-only buyer account and business profile creation.
- `GET /api/v1/buyers/me` — buyer's own profile.
- `GET /api/v1/buyers` — admin/factory-staff buyer directory.

## Product catalogue
- `GET /api/v1/products` — authenticated users list active products.
- `POST /api/v1/products` — admin/factory staff create products.
- `PUT /api/v1/products/{product_id}` — admin/factory staff update products.
- `DELETE /api/v1/products/{product_id}` — admin archives a product (soft delete).

## Orders
- `POST /api/v1/orders` — buyer submits a bulk or customized order.
- `GET /api/v1/orders` — buyer sees only their own orders; factory roles see all.
- `GET /api/v1/orders/{order_id}` — buyer can retrieve only their own order.
- `PATCH /api/v1/orders/{order_id}/review` — admin/factory staff review submitted orders.

Order item size quantities must add up exactly to `quantity_pairs`. Approval requires the factory-committed delivery date. The buyer-requested date and factory-committed date remain separate.

Use Swagger UI at `/docs` for local API exploration.

## Security notes
- Passwords are hashed using Argon2 through pwdlib.
- API routes use signed JWT bearer tokens and role checks.
- Buyer order queries are filtered using the authenticated buyer profile; cross-buyer order lookup returns 404.
- Do not expose publicly until HTTPS, production secrets, rate limiting, exact CORS origins, backups and monitoring are configured.

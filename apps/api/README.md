# Footflow API

## Local setup
1. From this directory, create and activate a Python virtual environment.
2. Install dependencies: `pip install -r requirements.txt`.
3. Copy `.env.example` to `.env` and replace `JWT_SECRET_KEY` with a long random secret.
4. From the repository root, start PostgreSQL: `docker compose up -d db`.
5. From this directory, apply schema: `alembic upgrade head`.
6. Create the first administrator: `python -m scripts.create_admin`.
7. Start the API: `uvicorn app.main:app --reload`.

## Endpoints
- `POST /api/v1/auth/login` — JSON email/password; returns a bearer access token.
- `GET /api/v1/auth/me` — current authenticated account.
- `POST /api/v1/buyers` — admin-only buyer account and business profile creation.
- `GET /api/v1/buyers/me` — buyer's own profile.
- `GET /api/v1/buyers` — admin/factory-staff buyer directory.

Use Swagger UI at `/docs` for local API exploration.

## Security notes
- Passwords are hashed using Argon2 through pwdlib.
- API routes use signed JWT bearer tokens and role checks.
- Buyer profile lookup is tied to the authenticated buyer user ID.
- Do not expose publicly until HTTPS, production secrets, rate limiting, exact CORS origins, backups and monitoring are configured.

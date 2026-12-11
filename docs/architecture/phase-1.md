# Phase 1 — Foundation

## Phase 1A — Completed in repository
- Monorepo foundation
- Next.js application shell
- FastAPI health endpoint
- PostgreSQL Docker Compose service
- Initial footwear order and individual-pair domain models

## Phase 1B — Implemented in repository
- User roles: admin, buyer, factory_staff
- Argon2 password hashing
- JWT login and authenticated account endpoint
- Admin-only buyer account creation
- Buyer self-profile endpoint
- Admin/factory-staff buyer directory
- SQLAlchemy database session and settings
- Alembic environment and initial schema revision
- First-admin CLI script

## Local verification still required
- Install Python dependencies and start PostgreSQL
- Apply `alembic upgrade head`
- Create administrator and start API
- Exercise login and buyer endpoints through Swagger UI
- Add automated tests for role restrictions and buyer isolation
- Run Next.js lint and production build

## Next increment — Phase 1C
- Product catalogue CRUD
- Buyer-facing product catalogue
- Order submission for bulk and customized footwear
- Size-wise quantity breakdown validation
- Admin order review and approval workflow

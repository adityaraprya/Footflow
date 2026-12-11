# Footflow

A single-factory leather footwear manufacturing platform for multi-buyer order intake, production operations, and individual-pair traceability.

## Phase 1 foundation
- Next.js responsive web application (buyer portal and factory workspace)
- FastAPI backend
- PostgreSQL database
- Initial domain model for buyers, products, orders, order items, pair units, and production events
- Docker Compose for local PostgreSQL

## Architecture decisions
1. One factory in the initial release.
2. Buyers have separate accounts and may only access their own orders.
3. Every physical pair receives a unique, immutable pair code and QR identity.
4. Production history is event-based and auditable.
5. Bulk component operations can be recorded against a batch and associated with pair units.
6. The responsive web app is the initial mobile experience; native apps can follow.
7. Requested delivery date and factory-committed delivery date are separate.
8. Production routing is configurable by product.

## Repository
- `apps/web` — Next.js + TypeScript frontend
- `apps/api` — FastAPI backend
- `docs/architecture` — architecture decisions and roadmap
- `docker-compose.yml` — local PostgreSQL

## Run locally

### Database
From the repository root:
```bash
docker compose up -d db
```

### API
```bash
cd apps/api
python -m venv .venv
# Windows: .venv\\Scripts\\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```
API: http://localhost:8000 — docs: http://localhost:8000/docs

### Web
```bash
cd apps/web
npm install
npm run dev
```
Web: http://localhost:3000

> The initial dashboard uses clearly labelled sample data. Do not use it as live factory reporting until authentication, authorization, and database integration are implemented.

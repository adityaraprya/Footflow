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

## Phase 1C — Implemented in repository
- Product catalogue create, list, update and archive endpoints
- Buyer-facing active product catalogue
- Bulk and customized order submission endpoint
- Size-wise quantity validation (breakdown must equal total pairs)
- Buyer order list and detail endpoints with server-side buyer scoping
- Admin/factory-staff order review endpoint
- Factory approval requires a committed delivery date
- Requested and committed delivery dates remain separate

## Local verification still required for Phase 1C
- Apply Alembic revisions against a fresh PostgreSQL database
- Create admin and buyer accounts
- Exercise product and order endpoints in Swagger UI
- Verify buyer A cannot list or fetch buyer B's orders
- Verify invalid size totals are rejected
- Add automated API tests before production use

## Next increment — Phase 1D
- Pair-unit creation from approved order quantities
- Unique pair codes and QR code generation
- Production stages and configurable routing
- Batch-level operation recording linked to individual pairs
- Supervisor scan/update workflow and buyer-facing progress timeline


## Phase 1D — Individual pair traceability

Implemented the first production traceability layer:

- Approved order quantities generate one unique `FFP-` pair code per physical pair, using the item's size breakdown.
- Generation is idempotent when the complete pair set already exists; partial generation is surfaced as a conflict for manual review.
- Factory staff can append stage/quality events for a pair or record a batch operation linked to its member pairs.
- QR PNG endpoint encodes only the pair code.
- Buyer timeline access is scoped through pair → order item → order → buyer, and buyer responses omit internal notes and operator IDs.
- Packing requires a quality-pass state; dispatch requires packed state.

Initial stages are a shared standard list. Configurable per-product routing, material consumption, rework workflow detail, QC checklists, dispatch documents, and live push updates remain future work. Implementation is committed but not yet locally tested or validated against a running database.

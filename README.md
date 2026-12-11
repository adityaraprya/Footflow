# Footflow

A single-factory leather footwear manufacturing platform for multi-buyer order intake, production operations, and individual-pair traceability.

## Product decisions
- Single manufacturing facility for the initial release.
- Multiple buyer accounts with strict buyer-level data isolation.
- Bulk and customized footwear orders.
- Unique QR identity and traceability for every physical pair.
- Responsive web experience for buyers and factory teams; PWA/mobile enhancements follow.
- Requested delivery date is separate from the factory-committed delivery date.

## Current implementation
### Phase 1A — Foundation
- Next.js + TypeScript web application shell
- FastAPI backend and health endpoint
- PostgreSQL Docker Compose service
- Initial SQLAlchemy domain models

### Phase 1B — Authentication and buyer foundation
- User roles: admin, buyer, factory_staff
- Argon2 password hashing
- JWT bearer authentication
- Authenticated account endpoint
- Admin-only buyer account creation
- Buyer self-profile endpoint
- Admin/factory-staff buyer directory endpoint
- Alembic migration setup and initial schema revision
- CLI for creating the first administrator

### Phase 1C — Product catalogue and order intake
- Product catalogue create/list/update/archive API
- Buyer product browsing
- Bulk and customized order submission
- Size-wise quantity validation
- Buyer-scoped order list and detail APIs
- Factory review and approval with committed delivery date

> The dashboard is API-connected and provides role-aware workspaces for buyers and factory teams. Production, inventory, planning, scheduling, quality, shipment, procurement and costing features are implemented in the current codebase. The automated CI suite validates API behavior on SQLite and runs frontend lint/build checks; production PostgreSQL migration, locking/concurrency and end-to-end deployment validation remain separate release tasks.

## Repository
- `apps/web` — Next.js + TypeScript frontend
- `apps/api` — FastAPI backend, models, auth and buyer routes
- `apps/api/migrations` — Alembic migrations
- `docs/architecture` — architecture decisions and roadmap
- `docker-compose.yml` — local PostgreSQL

## Run locally

### 1. Start PostgreSQL
From the repository root:
```bash
docker compose up -d db
```

### 2. Configure and run the API
```bash
cd apps/api
python -m venv .venv
# Windows: .venv\\Scripts\\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
# Copy .env.example to .env and set JWT_SECRET_KEY to a long random value.
alembic upgrade head
python -m scripts.create_admin
uvicorn app.main:app --reload
```
API: http://localhost:8000 — docs: http://localhost:8000/docs

### 3. Run the web application
In a second terminal:
```bash
cd apps/web
npm install
npm run dev
```
Web: http://localhost:3000

## Initial API endpoints
- `POST /api/v1/auth/login`
- `GET /api/v1/auth/me`
- `POST /api/v1/buyers` (admin only)
- `GET /api/v1/buyers/me` (buyer only)
- `GET /api/v1/buyers` (admin/factory staff)

## Security before production
Set a unique production JWT secret, enforce HTTPS, configure exact frontend origins, add rate limiting and monitoring, back up PostgreSQL, and verify authorization tests before inviting real buyers.


### Phase 1D — Individual pair tracking

The API now includes pair-level production records, batch-to-pair association, append-only production event endpoints, buyer-scoped pair timelines, and QR PNG generation. Pair records are generated from approved order size breakdowns. See [API documentation](apps/api/README.md) and [Phase 1 architecture](docs/architecture/phase-1.md).

**Validation status:** automated API tests, frontend lint and production build are run by GitHub Actions. The latest CI run is linked in the repository's Actions workflow; PostgreSQL integration and end-to-end deployment checks remain pending.


### Phase 1E — API-connected web workspace

The Next.js web app now includes a sign-in screen, role-aware workspace, live order list, product catalogue, buyer order submission form with size-breakdown validation, and factory order approval/rejection controls. It reads data from the FastAPI service rather than the former hard-coded dashboard sample metrics.

Configure `apps/web/.env.local` from `.env.example` and set `NEXT_PUBLIC_API_BASE_URL` to the API origin. Configure the API's `CORS_ORIGINS` as a comma-separated allowlist of exact frontend origins. The frontend keeps the access token in in-memory React state; a page reload requires signing in again.

**Validation status:** frontend lint/build and API automated tests are covered by GitHub Actions. Browser-based end-to-end testing and production deployment validation remain outstanding.


### Phase 1F — Factory production workbench

The web workspace now has a factory queue, pair generation and selection, batch updates, per-pair event entry, authenticated QR image display, and a scanner-input station for keyboard-wedge QR scanners. Buyers can view their own pair codes and production timelines. The API includes order-scoped pair listing and stage checks for QC, packing, and dispatch.

Camera scanning, detailed QC, inventory consumption, dispatch documentation, and end-to-end validation remain outstanding.


### Phase 1G — Inventory and material management

The API now includes material and supplier masters, stock receipts, order-level reservations, partial material issues, reservation release, stock-level summaries, low-stock flags and a stock movement history. Inventory is restricted to factory roles. See [API documentation](apps/api/README.md).

**Validation status:** committed as implementation code; database migrations, API integration, concurrency behavior and automated tests have not yet been run or verified.


### Phase 1H — Factory inventory workbench

The factory workspace now includes an Inventory tab for admin and factory-staff accounts. It provides material SKU creation, supplier creation, stock receipts, on-hand/reserved/available stock visibility, low-stock warnings, order-level material reservations, partial material issue, and reservation release. The panel consumes the existing role-protected inventory API; buyers do not see the tab.

The order reservation form currently accepts the approved order UUID. Material requirements are entered manually; automatic bills of materials and production-linked consumption are later increments.

**Validation status:** implementation committed; run the Next.js typecheck/build and exercise the API against PostgreSQL before operational use.


### Phase 1I — Automated quality gates

Added API tests for buyer data isolation, factory-only inventory access, inventory receipt/reservation/partial-issue arithmetic, production QC gates, pair status progression and timeline retrieval. GitHub Actions now runs the API suite on SQLite and runs frontend ESLint plus a Next.js production build on pushes and pull requests to `main`.

The CI workflow is committed, but its first GitHub Actions run must complete before the project can be described as passing CI. SQLite tests do not replace PostgreSQL migration, locking and concurrency validation.


### Phase 1J — Product routing and production planning

The API now supports product-specific ordered production stages, estimated minutes per pair, bill-of-materials lines, wastage-aware order material calculations, estimated labor totals, and manually scheduled order-item production plans. Factory-only planning endpoints require approved/in-production orders. See the API README for endpoint details.

Planning tests cover BOM/wastage arithmetic, labour estimates, plan creation, duplicate plan prevention and buyer access denial. A planning workbench and later scheduling module are implemented; automatic material reservations and automatic schedule optimization remain out of scope.


### Phase 1K — Production planning workbench

The factory workspace now includes a production planning tab connected to the Phase 1J planning API. Factory users can configure ordered product routing stages and bill-of-material lines, select approved or in-production orders, review material requirements including BOM wastage and estimated labour, and create/list order-item production plans with a shared manual date window.

The workbench uses existing catalogue products and inventory materials. It does not claim finite-capacity scheduling, machine/operator assignment, automatic stock reservation, or live rescheduling.


### Phase 1L — Factory scheduling engine

Added workstation, operator, weekly shift and schedule allocation records. Factory users can register workstations with parallel capacity, register operators by skill department, configure weekday shift windows and allocate product routing stages against production plans. The API rejects allocations outside the plan window or shift, over-capacity workstation overlaps, operator double-booking and department mismatches. Configure `FACTORY_TIMEZONE` to match the actual factory location.

The scheduling workbench is available as a factory-only tab. It is a constraint-checked allocation tool, not an automatic optimizer: it does not yet sequence all route stages, split work by pair quantity, forecast bottlenecks, or reschedule automatically. Overnight shifts and PostgreSQL concurrency integration validation remain outstanding.


### Phase 1M — Quality control and defect management

Added product-specific QC checklist templates, pair-level inspection records, checklist results, structured defect records, corrective-work resolution and quality metrics. The QC gate transitions an eligible pair to passed or quality hold; held pairs require a successful reinspection before packing. The factory quality workbench supports checklist setup, inspection entry, defect recording and pair inspection history.

Metrics include first-pass yield, calculated as the share of inspected pairs whose earliest recorded inspection passed. The feature is an operational foundation: configurable defect codes by factory, photo evidence, calibration controls, independent QC sign-off, scrap disposition and buyer-facing quality certificates are not yet implemented.


### Phase 1N — Dispatch and shipment management

Added outbound shipment records with pair-level allocation, carrier and tracking references, dispatch events, delivery tracking history and buyer-scoped shipment visibility. Only QC-passed and packed pairs can be dispatched, and each pair can be allocated to one shipment. Partial shipments are supported. Orders become completed only when every generated pair has been shipped and all shipments are marked delivered. The factory workspace creates dispatches and records tracking updates; buyers can view their own shipment details and event history.

Carrier API integration, freight calculation, printable delivery challans/invoices, carton weight/dimensions, proof-of-delivery documents, returns and RTO workflows remain future increments.


### Phase 1O — Procurement and supplier management

Added supplier quotation capture with material-level prices, minimum order quantities and lead times; draft purchase orders with quotation validation; admin-only PO approval/rejection; partial/full goods receipt notes; accepted/rejected quantity recording; and supplier performance summaries. Accepted quantities post directly to the existing stock movement ledger using the approved PO unit cost. Rejected quantities remain recorded but do not increase available inventory. Goods cannot be received against draft or rejected purchase orders, and over-receipt is blocked.

Supplier email/RFQ dispatch, multi-currency and tax handling, invoice matching, payments, supplier returns, supplier self-service and automated replenishment remain future work.


### Phase 1P — Manufacturing costing and profitability

Added factory-wide estimated labour and overhead assumptions, admin-managed selling prices per order item, order cost-entry ledger for actual labour/overhead/other costs, BOM-based estimated material costs using weighted-average receipt prices, and actual material cost snapshots on new inventory issues. The costing report compares estimated and actual-known costs by order item, calculates revenue and gross margin where selling prices are present, and flags historical unpriced issues rather than silently treating them as zero. Factory roles can review costing reports; only admins can set factory-wide assumptions and selling prices.


## Automated validation

The [Footflow CI workflow](.github/workflows/ci.yml) runs on pushes and pull requests targeting `main`:
- API test suite on Python 3.12 with SQLite.
- Frontend ESLint and Next.js production build on Node.js 22.

The latest recorded run on the current costing commit passed both jobs. This CI does not validate PostgreSQL migration execution, PostgreSQL row-locking/concurrency, browser end-to-end flows or production deployment.


## Phase 1Q — PostgreSQL integration and migration reliability

The Alembic history contained two independent revision branches: inventory-led costing and production-batch tracking. A graph-only merge revision, `0010_merge_heads`, joins both branches into one upgrade path. CI now provisions PostgreSQL 16, asserts that Alembic exposes exactly one head, and applies the complete migration history to a clean database. Existing SQLite API tests and frontend lint/build checks remain in place. This is migration integration coverage, not a substitute for PostgreSQL concurrency/load tests or browser end-to-end tests.


## Phase 1R — Transaction integrity hardening

Production pair generation now locks the parent order while checking and creating pair units, preventing concurrent requests from independently generating the same order's pairs. Pair event updates and batch pair transitions lock the affected pair rows. Shipment creation locks the parent order and pair rows in a stable order while allocating pairs, complementing the database uniqueness constraint on shipment-pair allocation. These locks are effective on PostgreSQL; SQLite tests verify business behavior but do not emulate PostgreSQL row-level locking. Dedicated multi-session PostgreSQL concurrency tests and load tests remain a release gate.


## Phase 1S — End-to-end lifecycle acceptance

Added an API-level acceptance test that submits an order as a buyer, approves it as factory staff, generates individually tracked pairs, configures and passes product QC, packs the pairs, dispatches a shipment, exposes shipment tracking to the buyer, records delivery, and verifies the order reaches completed status. This validates the connected application workflow against the test database. It is not a browser-based UI test, external courier integration test, or PostgreSQL multi-session concurrency test.


## Phase 1T — Factory operations control tower

The factory/admin overview now includes a dedicated operations dashboard. It summarizes orders awaiting review, active orders, generated pair records, and active orders past their committed delivery dates. It loads pair-level status distributions from the production API and lists priority orders with their committed dates. The dashboard is read-only and refreshable; it does not fabricate inventory shortage, operator utilization, workstation capacity, or shift metrics. Those require dedicated data-backed endpoints and are explicitly deferred.


## Phase 1U — Inventory intelligence and BOM material planning

- Added order-specific material readiness using active product BOM quantities and wastage, current physical stock, existing reservations, and quantities already issued to the order.
- Added an all-or-nothing BOM reservation endpoint. It locks the order and required material rows, checks every material before writing, and returns a shortage breakdown without creating partial reservations when stock is insufficient.
- Reservation is repeat-safe: already issued and still-active reserved quantities count toward the order requirement, so repeated requests do not create duplicate coverage.
- Production Planning now displays required, available, and shortage quantities and offers a reserve action. The factory overview surfaces materials whose available quantity is at or below their configured reorder level.
- Procurement remains a manual workflow: shortage alerts do not automatically create purchase orders or send supplier requests. Reorder level alerts and order-specific BOM shortages are distinct indicators.


### Phase 1V — Production capacity intelligence

- Added a factory-only capacity snapshot API for a bounded date window (maximum 31 days), using the configured factory timezone, active workstations/operators and recurring weekday shifts.
- Reports scheduled workstation hours against available workstation slot-hours, assigned operator hours against available operator shift-hours, department-level utilization and schedule blocks without an assigned operator.
- The factory control tower now displays the next seven days of capacity indicators alongside order, pair and inventory metrics.
- Utilization is calculated from planned schedule blocks and configured shift calendars. It is not measured machine runtime, operator attendance, productivity or proof that a shift actually operated.


### Phase 1W — Production execution intelligence

- Added a factory-only execution summary that compares scheduled workstation stage blocks with pair-level production events recorded for the corresponding order item and stage.
- Reports pair-stage recording coverage, overdue schedule blocks, missing pair-stage records, and stage-level attention indicators.
- The factory control tower now combines order/pair status, inventory reorder alerts, recurring-shift capacity estimates, and planned-versus-recorded execution.
- Execution indicators are evidence of records in Footflow, not proof of physical work. Missing events may reflect delayed data entry; a stage event is not independently verified machine output or worker attendance.
- Overdue checks use scheduled block end times and the current UTC clock. Only active orders and schedule blocks marked scheduled are included.


### Phase 1X — Pair traceability and production audit view

- Added a factory-only pair traceability endpoint, GET /api/v1/production/pairs/{pair_code}/traceability, joining pair identity, order context, production events, operator attribution, quality inspections, defects, order-linked material movements and shipment tracking.
- The production workbench can load the joined traceability record for an individual pair.
- Pair-level standard stage updates are checked against the recorded stage history and cannot move backwards. Batch stage updates apply the same check to each selected pair.
- Existing production events are append-only through the application API; this is application-level behavior, not a database-enforced immutable ledger or tamper-evident audit log.
- Material movements are order-linked rather than pair-linked. Defect resolution remains a mutable status field, and a separate immutable resolution history is not yet implemented.
- Traceability reflects information entered into Footflow and does not constitute independent physical verification.


### Phase 1Y — Advanced audit and compliance

- Added an append-only `audit_events` ledger with actor reference, action, entity, source IDs, before/after JSON snapshots, optional request correlation ID and timestamp.
- Audit rows are written in the same database transaction as selected order submissions/reviews, individual and batch production events, QC inspections, defect creation/resolution, shipment dispatch and shipment tracking updates.
- Added factory-only audit search with filters for action, entity type, actor, order, pair and date range. Administrators can export up to 10,000 matching rows as CSV.
- Added a factory workspace audit panel. Buyer accounts cannot access internal audit endpoints.
- Audit mutation is blocked by SQLAlchemy ORM guards and PostgreSQL/SQLite database triggers installed by migration `0011_audit_events`. Audit references are stored as identifiers rather than cascading foreign keys so source deletion cannot rewrite historical rows.
- The initial schema migration dynamically creates current metadata; migration 0011 checks for an existing audit table/indexes before creating them, then installs immutability triggers.
- Audit coverage is limited to the listed workflows; it is not yet a universal audit of every application mutation or a cryptographically signed/tamper-evident external ledger. Existing records are not retroactively backfilled.

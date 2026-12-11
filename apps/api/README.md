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


## Production and pair traceability (Phase 1D)

After an order is approved, factory staff can generate one traceable record per physical pair:

- `POST /api/v1/production/orders/{order_id}/generate-pairs` — creates pair IDs from each order item's validated size breakdown. Repeated calls return the existing complete set rather than creating duplicates.
- `GET /api/v1/production/pairs/{pair_code}` — returns the pair's buyer-safe production timeline. Buyers can access only pairs belonging to their own orders.
- `POST /api/v1/production/pairs/{pair_code}/events` — factory staff append a stage or quality event.
- `POST /api/v1/production/batches` — records one batch operation and associates its member pairs, with one event per pair.
- `GET /api/v1/production/qr/{pair_code}` — returns a PNG QR code containing the pair code (factory roles only).

Initial supported stages: material preparation, cutting, skiving, stitching, lasting, sole attaching, finishing, quality control, packing, and dispatch. The initial route is a shared standard list; product-specific routing remains a later enhancement.

Status rules prevent packing before QC pass and dispatch before packing. Pair event history is append-only through the API; internal notes and operator identifiers are excluded from buyer timeline responses. QR payloads contain only the non-secret pair code.

Install dependencies and apply migrations before using these endpoints:

```bash
pip install -r requirements.txt
alembic upgrade head
```

This phase has been committed but has not yet been exercised against a live database or verified with automated tests. Run the API and add role-isolation, migration, pair-generation, and status-transition tests before production use.


## Factory workbench and buyer pair tracking (Phase 1F)

- `GET /api/v1/production/orders/{order_id}/pairs` — lists pair records for an order. Factory roles can list any order; buyers are restricted to their own order.
- The web factory workbench generates pair records, selects pairs for batch processing, records pair events, and displays authenticated QR images.
- A USB/Bluetooth QR scanner operating as a keyboard input can enter a pair code into the scan station. Camera-based scanning is not included yet.
- Buyers can view pair codes and buyer-safe production timelines for their own approved/in-production orders.
- Batch requests accept an event type. Quality hold/pass must be recorded at quality control, packed at packing, and dispatched at dispatch. Pair state checks still enforce QC pass before packing and packing before dispatch.

The web workbench is an initial operational UI. It has not yet been verified in a browser or against a running database.


## Inventory and material management (Phase 1G)

Factory-only endpoints (admin and factory staff):

- `GET/POST /api/v1/inventory/materials` — list active materials and create material SKUs. Categories: leather, sole, adhesive, thread, accessory, packaging, other.
- `GET/POST /api/v1/inventory/suppliers` — supplier directory and supplier creation.
- `GET /api/v1/inventory/stock` — on-hand, reserved, available and low-stock status by material.
- `POST /api/v1/inventory/receipts` — record a positive stock receipt, optionally linked to a supplier and unit cost.
- `POST /api/v1/inventory/reservations` — reserve available stock for an approved or in-production order.
- `POST /api/v1/inventory/reservations/{reservation_id}/release` — release an active reservation.
- `POST /api/v1/inventory/issues` — issue material against a reservation; partial issues are supported.
- `GET /api/v1/inventory/reservations` — inspect reservations, optionally filtered by order.
- `GET /api/v1/inventory/movements` — inspect the latest 500 stock ledger entries, optionally filtered by material.

Stock is measured in the material's configured unit. Receipts increase on-hand quantity; issues decrease it; active unissued reservations reduce available quantity without changing physical on-hand stock. Stock movement rows are treated as an append-only ledger by the API. PostgreSQL row locks are used around reservation/issue operations to reduce concurrent over-allocation. Inventory endpoints are not available to buyer accounts.

The initial increment supports supplier attribution on receipts but does not yet include purchase-order workflows, supplier invoices, physical stock counts, multi-location bins, material BOMs, or automated consumption from production events. Configure reorder levels in the same unit as the material.


## Factory inventory workbench (Phase 1H)

The factory web workspace exposes an Inventory tab for admin and factory-staff users. It provides material and supplier creation, receipt entry, stock-level visibility, low-stock flags, order-level reservations, partial issue and reservation release. The buyer workspace does not render this tab. The reservation form accepts an order UUID; material quantities are manually planned in this increment.


## Automated API tests

Install the development test dependencies from `requirements.txt`, then run from `apps/api`:

```bash
python -m pytest -q
```

The test suite uses an isolated in-memory SQLite database and covers buyer order isolation, buyer denial from factory inventory, inventory receipt/reservation/partial issue arithmetic, and production QC/packing/dispatch status gates. The GitHub Actions workflow runs this suite and the frontend lint/build checks.

SQLite coverage is not a substitute for PostgreSQL-specific migration and row-lock/concurrency tests. Those checks remain required before production deployment.


## Product routing, BOM and production planning (Phase 1J)

Factory roles can configure each catalogue product independently:

- `POST /api/v1/planning/products/{product_id}/routing/stages` — add an ordered production stage with estimated minutes per pair.
- `POST /api/v1/planning/products/{product_id}/bom` — add a material requirement per pair and a wastage percentage.
- `GET /api/v1/planning/products/{product_id}/configuration` — inspect the active route and BOM.
- `GET /api/v1/planning/orders/{order_id}/requirements` — calculate order-level material requirements, including BOM wastage, and estimated labor minutes.
- `POST /api/v1/planning/orders/{order_id}/plans` — create a manually scheduled plan for each order item using one planned start/end window.
- `GET /api/v1/planning/orders/{order_id}/plans` — retrieve plans for an order.

Planning is limited to approved or in-production orders. Every order item must reference an active catalogue product with at least one active route stage and BOM line. Material requirements are calculated as quantity-per-pair × order pairs × (1 + wastage%). Labor estimates sum configured stage minutes per pair × order pairs.

This increment provides estimates and manual date windows, not finite-capacity scheduling. It does not yet reserve materials automatically, assign operators/workstations, split work across shifts, or calculate a guaranteed completion date. Custom product variants may require distinct product configurations. Apply `alembic upgrade head` to install revision `0004_production_planning`.


## Factory scheduling (Phase 1L)

Factory-only endpoints:
- `GET/POST /api/v1/scheduling/workstations` — list and register workstations with a parallel booking capacity.
- `GET/POST /api/v1/scheduling/operators` — list and register factory operators with a skill department.
- `GET/POST /api/v1/scheduling/shifts` — list and define weekly weekday shift windows (Monday=0 through Sunday=6).
- `GET /api/v1/scheduling/schedule` — list schedule allocations; optional `starts_from` and `ends_before` filters.
- `POST /api/v1/scheduling/schedule` — allocate a product routing stage to a workstation and optional operator against a production plan.

The scheduler validates active product routing, plan date window, factory-local weekday/shift coverage, workstation parallel capacity, operator skill department and operator overlap. Overlap windows use half-open intervals (a booking ending at 11:00 does not conflict with one starting at 11:00). Overnight shift blocks are not supported. Set `FACTORY_TIMEZONE` to the factory's IANA timezone; the default is `Asia/Kolkata`. Workstation row locking serializes competing allocations on PostgreSQL, but concurrency behavior still requires a PostgreSQL integration test.


## Quality control and defect management (Phase 1M)

Factory-only endpoints:
- `GET /api/v1/quality/products/{product_id}/checklist` — list active product QC checks.
- `POST /api/v1/quality/products/{product_id}/checklist` — add a required/optional check.
- `POST /api/v1/quality/pairs/{pair_code}/inspections` — record an inspection, checklist results, optional defects and pass/fail/hold outcome.
- `GET /api/v1/quality/pairs/{pair_code}/history` — retrieve pair inspection history.
- `POST /api/v1/quality/defects/{defect_id}/resolve` — record corrective-work completion and resolver.
- `GET /api/v1/quality/metrics` — inspection count, distinct pairs inspected, defects, open defects and first-pass yield.

Inspections are append-only records. Checklist results and defects are associated with the inspection and individual pair. A pass moves an eligible pair to `passed`; fail/hold moves it to `quality_hold`. A held pair must be reinspected and pass before packing. Defect resolution does not itself release a pair from hold. Required checklist items must be answered; a pass cannot include failed checks or defects. Buyers cannot access factory QC endpoints.


## Dispatch and shipment tracking (Phase 1N)

Factory-only:
- `POST /api/v1/shipments/orders/{order_id}` — create a shipment from one or more packed pair codes. Supports partial shipments, carrier, optional tracking number and dispatch reference.
- `POST /api/v1/shipments/{shipment_id}/events` — append a carrier/delivery tracking event: picked up, in transit, out for delivery, delivered or exception.

Factory and buyer:
- `GET /api/v1/shipments` — list shipments. Buyer results are restricted to shipments belonging to that buyer's orders.
- `GET /api/v1/shipments/{shipment_id}` — shipment detail, included pair identities and tracking history; buyer access is ownership-scoped.

Shipment creation requires every pair to be in packed status. Each physical pair can be allocated to one shipment only. Dispatch updates pair status and appends a production event. Orders remain partially dispatched while any pairs remain unshipped or undelivered; an order becomes completed only after all generated pairs are allocated to shipments and every shipment is marked delivered. Delivery events close the shipment to further updates. Tracking history is append-only through the API.

This phase records shipment and delivery status; it does not integrate carrier APIs, calculate freight, generate printable challan/invoice PDFs, manage carton dimensions/weights, collect proof-of-delivery signatures or support returns/RTO.


## Procurement and supplier management (Phase 1O)

Factory roles:
- `POST /api/v1/procurement/quotations` — record supplier quotation headers and material price/MOQ/lead-time lines.
- `GET /api/v1/procurement/quotations` — list quotations.
- `POST /api/v1/procurement/purchase-orders` — create a draft PO, optionally tied to a supplier quotation.
- `GET /api/v1/procurement/purchase-orders` and `GET /api/v1/procurement/purchase-orders/{po_id}` — list and inspect POs.
- `POST /api/v1/procurement/purchase-orders/{po_id}/receipts` — post partial/full goods receipts against approved POs.
- `GET /api/v1/procurement/goods-receipts` — GRN register.
- `GET /api/v1/procurement/supplier-performance` — PO value, received and rejected quantity and rejection-rate summary.

Admin only:
- `POST /api/v1/procurement/purchase-orders/{po_id}/approval` — approve or reject a draft PO.

A PO linked to a quotation must use the same supplier, quoted material and quoted unit price, and meet the quoted minimum order quantity. Only approved POs can receive goods. Receipt quantities cannot exceed the remaining ordered quantity. Accepted goods create positive inventory ledger movements at the PO unit price; rejected goods are recorded in the GRN but do not enter stock. Partial receipts remain open until all ordered quantities have been accounted for. Supplier performance is based on recorded PO/GRN history.

The current quotation form records one material line per quotation submission. This phase does not include email/RFQ dispatch, multi-currency or tax calculations, invoice matching, payment execution, returns to supplier, supplier portal access or automatic reordering.


## Manufacturing costing and profitability (Phase 1P)

Factory roles:
- `GET /api/v1/costing/assumptions` — view currency, estimated labour rate/hour and estimated overhead/pair.
- `GET /api/v1/costing/orders/{order_id}/report` — order/item estimate and actual-known cost report.
- `POST /api/v1/costing/orders/{order_id}/entries` — record actual direct labour minutes, overhead or other cost, optionally assigned to an order item.
- `GET /api/v1/costing/profitability` — order-level profitability register.

Admin only:
- `PUT /api/v1/costing/assumptions` — configure currency, labour rate and overhead/pair.
- `PATCH /api/v1/costing/orders/{order_id}/items/{item_id}/selling-price` — set selling price per pair.

Estimated material cost uses active product BOM quantities plus wastage multiplied by the weighted average of recorded positive receipt movements with unit cost. Estimated labour uses production-plan minutes and the configured hourly rate; estimated overhead uses configured overhead per pair. Actual material cost uses issued stock movement quantities and their captured unit-cost snapshot. New inventory issues now capture a weighted average receipt cost. Direct labour is calculated from recorded minutes and the captured hourly rate; overhead and other costs are manually recorded. Order-level cost entries are allocated to order items in proportion to pair quantity.

Revenue and gross margin remain unavailable until every order item has a selling price. Historical material issues created before cost snapshots are not retroactively valued; reports flag their unpriced quantity and mark actual cost as incomplete. Gross profit is explicitly reported on known actual costs and may overstate profit when actual cost is incomplete. This is a management estimate, not statutory accounting or tax reporting. No tax, freight, depreciation, work-in-progress valuation, finished-goods valuation, invoice matching or accounting-system integration is included.


## Automated validation and operational limits

GitHub Actions runs the API tests on SQLite and checks the web application with ESLint and a Next.js production build. These checks do not replace running Alembic against PostgreSQL, testing PostgreSQL locking/concurrency, or browser-based end-to-end and deployment validation. Apply schema changes with `alembic upgrade head` after configuring the target database URL.


## PostgreSQL migration CI

The `postgres-migrations` GitHub Actions job starts PostgreSQL 16, verifies the Alembic graph has one head, and runs `alembic upgrade head` against an empty CI database. The migration graph merge is `0010_merge_heads`, joining the production-batch branch with the inventory/procurement/costing branch. Run `alembic heads` locally to inspect the graph and `alembic upgrade head` after setting `DATABASE_URL` to the target PostgreSQL database.

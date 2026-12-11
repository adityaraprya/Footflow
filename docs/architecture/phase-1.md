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


## Phase 1F — Factory production workbench

The Next.js workspace now includes a factory production queue for approved orders, pair generation/lookup, a pair workbench, pair event entry, multi-pair batch recording, and authenticated QR image display. The scan station accepts a scanner that types the QR payload into a focused input (keyboard-wedge scanner) or manual pair-code entry. Buyers can list pair codes for their own eligible orders and view buyer-safe event timelines.

The API now exposes order-scoped pair listing and validates that quality hold/pass events occur at quality control, packing events at packing, and dispatch events at dispatch. Batch updates accept the same event types and apply pair status checks.

Still pending: camera-based scanning, automated stage progression/routing, richer QC checklists and defect codes, rework disposition, dispatch documents, inventory/material consumption, and automated tests. This phase is committed but not locally built or end-to-end tested.


## Phase 1G — Inventory and material management

Implemented in the repository:

- Material master records with unique SKU, category, unit, and optional leather type, colour and grade attributes.
- Supplier directory and supplier attribution on incoming stock receipts.
- Decimal-backed stock movement ledger for receipts and material issues.
- Order-level material reservations with partial issue and release support.
- Stock summary separates physical on-hand quantity, active unissued reservations, and available quantity.
- Low-stock flag compares available quantity against the material's reorder level.
- Inventory endpoints require admin or factory-staff roles; buyer accounts cannot access them.
- Reservation and issue operations use database row locks and reject quantities beyond available/reserved stock.

Not yet included: purchase orders, supplier invoice matching, multi-location inventory, stocktake/adjustment workflows, bills of materials, automatic material consumption from production events, and inventory UI. Implementation is committed but not locally tested against PostgreSQL or covered by automated tests.


## Phase 1H — Factory inventory workbench

The Next.js factory workspace now exposes an Inventory tab to admin and factory-staff roles. The panel supports material SKU and supplier creation, stock receipts, stock-level summaries, low-stock warnings, order reservations, partial issues and reservation release. It calls the Phase 1G inventory API directly and is not rendered for buyer accounts.

The reservation workflow uses an order UUID and manually specified material quantities. BOM-driven planning, purchase orders, invoice matching, physical stocktake, multi-location bins and automatic consumption from pair production events remain future work. The UI has not yet been typechecked, built or browser-tested.


## Phase 1I — Automated quality gates

Added API tests using an isolated in-memory SQLite database for:

- Buyer order isolation and buyer denial from factory-only inventory endpoints.
- Stock receipt, reservation and partial issue calculations.
- Rejection of reservations exceeding available stock.
- Pair generation and the QC-pass → packing → dispatch status lifecycle.
- Rejection of invalid QC stage and packing-before-QC transitions.

GitHub Actions now runs the API test suite and frontend ESLint/Next.js build on pushes and pull requests to `main`. The workflow has not yet been confirmed green. PostgreSQL migration behavior and true concurrent reservation behavior remain unverified; SQLite does not implement PostgreSQL row-level locking.


## Phase 1J — Product routing, BOM and production planning

Implemented API and database foundations for product-specific manufacturing configuration:

- Product route stages store sequence and estimated labor minutes per pair.
- Product BOM lines store material quantity per pair and percentage wastage.
- Factory-only endpoints manage and inspect routing and BOM configuration.
- Order requirements aggregate material quantities across order items and include configured wastage.
- Labor estimates sum stage minutes per pair multiplied by order quantity.
- Factory staff can create one manual date-window plan per order item and list plans by order.
- Planning endpoints are restricted to approved/in-production orders and factory roles.

Automated tests were added for BOM calculations, labor estimates, plan creation/duplicate prevention and buyer access denial. CI has not yet been confirmed green. This increment does not perform automatic stock reservations, finite-capacity scheduling, workstation/operator assignment, shift calendars or live production rescheduling. The planning API is implemented before its frontend workbench.


## Phase 1K — Production planning workbench

The Next.js factory workspace now exposes a Planning tab for admin and factory staff. It provides:

- Product selector backed by the active catalogue.
- Routing editor that appends the next sequence number and captures estimated minutes per pair.
- BOM editor linked to existing inventory material SKUs, including quantity per pair and wastage percentage.
- Approved/in-production order selector, requirements preview, aggregated material totals and estimated labour.
- Manual planned start/end window and plan listing for all order items in the selected order.
- Existing-plan visibility; duplicate creation remains rejected by the API.

The workbench does not implement finite capacity scheduling, workstation/operator/shift assignment, automatic stock reservations, or live rescheduling. Order items must already be linked to a catalogue product and that product must have both active routing and BOM configuration.


## Phase 1L — Factory scheduling engine

Implemented resource and calendar foundations:

- Workstation master with department and parallel booking capacity.
- Operator master with skill department.
- Weekly shift calendar by weekday and local start/end time.
- Schedule allocation linked to a production plan, workstation, routing stage and optional operator.
- Server-side validation for active route stage, plan date window, shift coverage, workstation capacity, operator skill match and operator double-booking.
- Factory-only API and responsive scheduling workbench.

The scheduler interprets shift calendars using `FACTORY_TIMEZONE` (default `Asia/Kolkata`). Configure this to the actual factory's IANA timezone before operations. Overnight shifts, stage dependency sequencing, quantity-based task splitting, automatic optimization and automatic rescheduling are not implemented. PostgreSQL row locking is used for workstation allocation, but SQLite tests cannot prove production concurrency behavior.


## Phase 1M — Quality control and defect management

The quality subsystem adds four related records: product checklist items, pair inspections, per-check results and pair defects. Each inspection stores the inspector, outcome, timestamp and notes; its check results and defects retain links to that inspection and physical pair. Corrective-work completion is recorded on the defect, while a pair on quality hold remains held until a subsequent QC inspection passes.

Factory-only API operations configure product checklists, record inspections, retrieve pair history, resolve defects and calculate quality metrics. The web workbench exposes checklist setup, pair inspection, defect entry and history. Required checks must be answered; a passing inspection cannot contain failed checks or defects. The metrics endpoint reports first-pass yield using each pair's earliest inspection outcome.

Out of scope: photo evidence, defect-code governance, independent second-person approval, scrap workflow, automated root-cause analysis and buyer-facing certificates.


## Phase 1N — Dispatch and shipment management

Shipment records associate one order with a carrier, optional tracking number and dispatch reference. Shipment-pair links allocate physical pair identities to outbound consignments, with a database uniqueness constraint preventing a pair from being assigned to multiple shipments. A shipment may contain only pairs that have passed QC and reached packed status. Shipment creation records dispatch events in the pair production history and supports partial order fulfilment.

Tracking events preserve event code, description, optional location, event time and recording user. Supported lifecycle updates include pickup, in transit, out for delivery, delivery exception and delivered. Delivered shipments are closed to later tracking updates. Buyer shipment queries are filtered through the buyer's order ownership. The order is marked completed only after every generated pair has been allocated and every shipment for those pairs has been delivered; otherwise it remains partially dispatched.

The web workspace supports factory dispatch creation and tracking updates, and buyer shipment history. Carrier integrations, automated tracking ingestion, challan PDF generation, cartonization, freight, proof-of-delivery attachments and returns are out of scope.


## Phase 1O — Procurement and supplier management

The procurement module adds supplier quotations, quotation lines, purchase orders, PO lines, goods receipts and receipt lines. Quotation lines retain material-specific unit prices, minimum order quantity and lead-time information. Draft purchase orders may reference a supplier quotation; when they do, supplier identity, quoted material, quoted unit price and minimum quantity are validated. Purchase-order approval/rejection is restricted to administrators.

Goods receipts are permitted only against approved or partially received POs. Each receipt line records physical received quantity, accepted quantity and rejected quantity. Accepted quantity is posted to the inventory movement ledger at the PO unit cost; rejected quantity is recorded without increasing stock. PO line received quantities are accumulated, partial receipts remain open, and the PO becomes received only when all ordered quantities have been accounted for. Supplier performance reports PO value, received quantity, rejected quantity and rejection percentage.

The factory UI supports quotation capture, draft PO creation, administrator approval, GRN posting and supplier performance review. The initial UI captures one material line per quotation/PO/GRN action. No supplier portal, RFQ email dispatch, currency/tax engine, invoice matching, payment processing, returns, automated reorder rules or external accounting integration is included.


## Phase 1P — Manufacturing costing and profitability

The costing module introduces factory-wide currency, estimated labour rate/hour and overhead/pair assumptions; selling price per pair on order items; and an order cost-entry ledger for direct labour, overhead and other production costs. Admins manage costing assumptions and selling prices. Factory roles can record production cost entries and review order-level and item-level reports.

Estimated material cost is calculated from active BOM quantities, wastage and weighted-average recorded receipt prices. Estimated labour cost uses production-plan labour minutes multiplied by the configured hourly rate. Estimated overhead uses the configured per-pair rate. Actual material cost is calculated from order-linked issue movements using unit-cost snapshots; the inventory issue workflow now captures a weighted average receipt cost at issue time. Direct labour entries store minutes and the rate used; overhead and other costs are entered as amounts. Order-level manual costs are allocated across items by pair quantity.

The report compares estimated cost with actual known cost, revenue and gross profit/margin. Revenue and margin are withheld when any item lacks a selling price. Historical issues without cost snapshots are flagged as unpriced and actual cost is marked incomplete; gross profit on known cost may overstate profit in that case. These are operational management estimates, not statutory accounting. Tax, freight, depreciation, WIP/finished goods valuation, supplier invoice matching, payment reconciliation and accounting integration are not included.


## Validation boundary

The automated GitHub Actions workflow runs API tests against SQLite and runs frontend lint/build checks. It does not prove the migration chain against a live PostgreSQL database, PostgreSQL row-lock/concurrency behavior, browser end-to-end workflows, or production deployment readiness. Run the Alembic upgrade against a disposable PostgreSQL database before treating a release as deployment-ready.


## Phase 1Q — PostgreSQL integration and migration reliability

The Alembic history contained two independent revision branches: inventory-led costing and production-batch tracking. A graph-only merge revision, `0010_merge_heads`, joins both branches into one upgrade path. CI now provisions PostgreSQL 16, asserts that Alembic exposes exactly one head, and applies the complete migration history to a clean database. Existing SQLite API tests and frontend lint/build checks remain in place. This is migration integration coverage, not a substitute for PostgreSQL concurrency/load tests or browser end-to-end tests.


## Phase 1R — Transaction integrity hardening

Production pair generation now locks the parent order while checking and creating pair units, preventing concurrent requests from independently generating the same order's pairs. Pair event updates and batch pair transitions lock the affected pair rows. Shipment creation locks the parent order and pair rows in a stable order while allocating pairs, complementing the database uniqueness constraint on shipment-pair allocation. These locks are effective on PostgreSQL; SQLite tests verify business behavior but do not emulate PostgreSQL row-level locking. Dedicated multi-session PostgreSQL concurrency tests and load tests remain a release gate.


## Phase 1T — Factory operations control tower

The factory/admin overview now includes a dedicated operations dashboard. It summarizes orders awaiting review, active orders, generated pair records, and active orders past their committed delivery dates. It loads pair-level status distributions from the production API and lists priority orders with their committed dates. The dashboard is read-only and refreshable; it does not fabricate inventory shortage, operator utilization, workstation capacity, or shift metrics. Those require dedicated data-backed endpoints and are explicitly deferred.


## Phase 1U — Inventory intelligence and BOM material planning

- Added order-specific material readiness using active product BOM quantities and wastage, current physical stock, existing reservations, and quantities already issued to the order.
- Added an all-or-nothing BOM reservation endpoint. It locks the order and required material rows, checks every material before writing, and returns a shortage breakdown without creating partial reservations when stock is insufficient.
- Reservation is repeat-safe: already issued and still-active reserved quantities count toward the order requirement, so repeated requests do not create duplicate coverage.
- Production Planning now displays required, available, and shortage quantities and offers a reserve action. The factory overview surfaces materials whose available quantity is at or below their configured reorder level.
- Procurement remains a manual workflow: shortage alerts do not automatically create purchase orders or send supplier requests. Reorder level alerts and order-specific BOM shortages are distinct indicators.


## Phase 1V — Production capacity intelligence

The scheduling API now exposes a factory-only capacity snapshot over a bounded date range of up to 31 days. It calculates available workstation slot-hours from active workstation parallel capacity and recurring weekday shifts, then compares those hours with scheduled blocks. Operator utilization compares assigned schedule hours with active operator shift-hours. Results include department-level breakdowns and blocks that have no assigned operator.

The factory control tower displays a seven-day snapshot alongside existing order, pair and inventory indicators. These figures are planning utilization estimates derived from configured shifts and schedule allocations; they are not sensor-measured machine runtime, attendance, actual productive time or an automatic bottleneck diagnosis. Overnight shifts remain unsupported by the scheduling calendar.


## Phase 1W — Production execution intelligence

A factory-only endpoint at GET /api/v1/production/execution compares each scheduled workstation stage block with pair-level production events recorded for the same order item and stage. The response includes the pair count for the order item, the number of pairs with a matching stage record, recording coverage, overdue blocks, remaining pair-stage records, and stage-level attention counts.

The factory control tower now displays these execution indicators together with the Phase 1V recurring-shift capacity snapshot. This is a comparison of schedule data with Footflow event records. Missing events do not prove that physical work has not happened, and a recorded event is not independent evidence of machine output, attendance, or quality. The endpoint currently considers active orders and schedule blocks marked scheduled; completed/cancelled orders and cancelled schedule blocks are excluded. It uses the server's UTC clock for overdue classification.


## Phase 1X — Pair traceability and production audit view

The factory-only endpoint GET /api/v1/production/pairs/{pair_code}/traceability joins the pair and order context with production event history, event recorder attribution, quality inspections, defects, order-linked stock movements, and shipment/tracking events. The production workbench exposes this record for a selected pair.

Standard pair stage updates are validated against prior stage-update events; a later standard stage cannot be followed by an earlier one. Batch updates use the same pair-level validation.

The current implementation does not claim a tamper-evident audit ledger. Production events are append-only through the application API, but database-level immutability is not enforced. Material movements are associated with orders rather than individual pairs. Defect resolution is still mutable and does not yet have its own immutable resolution-event history. These records reflect user-entered operational data, not independent proof of physical activity.


## Phase 1Y — Advanced audit and compliance

Added the append-only `audit_events` ledger with actor, action, entity, order/pair identifiers, before/after JSON snapshots, optional request ID and timestamp. Audit records are staged in the same transaction as selected order, production, quality, defect and shipment operations.

Factory users can search records by action, entity type, actor, order, pair and date range. Administrators can export up to 10,000 matching records as CSV. The factory workspace includes an audit review panel; buyer accounts are denied access.

Immutability is enforced at the ORM layer and with PostgreSQL/SQLite database triggers. Audit references are stored as identifiers without cascading foreign keys, preserving historical values if source records are later removed.

Coverage is currently limited to the explicitly instrumented workflows. This is not yet a universal audit of every application mutation or a cryptographically signed/tamper-evident external ledger. Historical records are not backfilled.

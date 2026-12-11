from decimal import Decimal

from app.models import (
    GoodsReceipt, Material, PurchaseOrder, PurchaseOrderLine, StockMovement,
    Supplier, UserRole,
)


def _procurement_setup(db_session):
    supplier = Supplier(name="Leather & Sole Supplies")
    material = Material(
        sku="PROC-LEATHER-01", name="Full Grain Leather",
        category="leather", unit="sq_ft", reorder_level=20,
    )
    db_session.add_all([supplier, material])
    db_session.commit()
    return supplier, material


def test_quotation_po_approval_and_partial_goods_receipts(
    client, db_session, make_user, auth_header
):
    staff = make_user(UserRole.factory_staff)
    admin = make_user(UserRole.admin)
    supplier, material = _procurement_setup(db_session)

    quote_response = client.post(
        "/api/v1/procurement/quotations",
        headers=auth_header(staff),
        json={
            "supplier_id": supplier.id,
            "quotation_number": "SUP-Q-2026-01",
            "lead_time_days": 7,
            "payment_terms": "Net 30",
            "lines": [{
                "material_id": material.id, "unit_price": 125.50,
                "minimum_order_quantity": 10, "lead_time_days": 5,
            }],
        },
    )
    assert quote_response.status_code == 201, quote_response.text
    quote = quote_response.json()
    quote_line_id = quote["lines"][0]["id"]

    po_response = client.post(
        "/api/v1/procurement/purchase-orders",
        headers=auth_header(staff),
        json={
            "supplier_id": supplier.id,
            "quotation_id": quote["id"],
            "expected_delivery_at": "2027-01-20T00:00:00Z",
            "lines": [{
                "material_id": material.id, "quotation_line_id": quote_line_id,
                "ordered_quantity": 20, "unit_price": 125.50,
            }],
        },
    )
    assert po_response.status_code == 201, po_response.text
    po = po_response.json()
    assert po["status"] == "draft"
    po_line_id = po["lines"][0]["id"]

    forbidden = client.post(
        f"/api/v1/procurement/purchase-orders/{po['id']}/approval",
        headers=auth_header(staff), json={"decision": "approve"},
    )
    assert forbidden.status_code == 403

    approved = client.post(
        f"/api/v1/procurement/purchase-orders/{po['id']}/approval",
        headers=auth_header(admin), json={"decision": "approve"},
    )
    assert approved.status_code == 200, approved.text
    assert approved.json()["status"] == "approved"

    first_receipt = client.post(
        f"/api/v1/procurement/purchase-orders/{po['id']}/receipts",
        headers=auth_header(staff),
        json={
            "supplier_delivery_note": "DN-001",
            "lines": [{
                "purchase_order_line_id": po_line_id,
                "received_quantity": 12, "accepted_quantity": 10,
                "notes": "Two square feet rejected due to damage",
            }],
        },
    )
    assert first_receipt.status_code == 201, first_receipt.text
    assert first_receipt.json()["lines"][0]["rejected_quantity"] == 2
    assert db_session.scalar(
        __import__("sqlalchemy").select(__import__("sqlalchemy").func.sum(StockMovement.quantity_delta))
        .where(StockMovement.material_id == material.id)
    ) == Decimal("10.000")
    db_session.refresh(db_session.get(PurchaseOrder, po["id"]))
    assert db_session.get(PurchaseOrder, po["id"]).status == "partially_received"

    over_receipt = client.post(
        f"/api/v1/procurement/purchase-orders/{po['id']}/receipts",
        headers=auth_header(staff),
        json={"lines": [{
            "purchase_order_line_id": po_line_id,
            "received_quantity": 9, "accepted_quantity": 9,
        }]},
    )
    assert over_receipt.status_code == 409

    final_receipt = client.post(
        f"/api/v1/procurement/purchase-orders/{po['id']}/receipts",
        headers=auth_header(staff),
        json={"lines": [{
            "purchase_order_line_id": po_line_id,
            "received_quantity": 8, "accepted_quantity": 8,
        }]},
    )
    assert final_receipt.status_code == 201, final_receipt.text
    assert db_session.get(PurchaseOrder, po["id"]).status == "received"
    assert db_session.scalar(
        __import__("sqlalchemy").select(__import__("sqlalchemy").func.sum(StockMovement.quantity_delta))
        .where(StockMovement.material_id == material.id)
    ) == Decimal("18.000")

    performance = client.get("/api/v1/procurement/supplier-performance", headers=auth_header(staff))
    assert performance.status_code == 200
    assert performance.json()[0]["received_quantity"] == 20
    assert performance.json()[0]["rejected_quantity"] == 2
    assert performance.json()[0]["rejection_rate_percent"] == 10


def test_po_cannot_be_received_before_approval_or_by_buyer(
    client, db_session, make_user, make_buyer, auth_header
):
    staff = make_user(UserRole.factory_staff)
    _, buyer = make_buyer("procurement-buyer")
    supplier, material = _procurement_setup(db_session)
    po = client.post(
        "/api/v1/procurement/purchase-orders",
        headers=auth_header(staff),
        json={
            "supplier_id": supplier.id,
            "lines": [{"material_id": material.id, "ordered_quantity": 5, "unit_price": 10}],
        },
    )
    assert po.status_code == 201, po.text
    po_id = po.json()["id"]

    blocked = client.post(
        f"/api/v1/procurement/purchase-orders/{po_id}/receipts",
        headers=auth_header(staff),
        json={"lines": [{
            "purchase_order_line_id": po.json()["lines"][0]["id"],
            "received_quantity": 1, "accepted_quantity": 1,
        }]},
    )
    assert blocked.status_code == 409

    buyer_user = db_session.get(__import__("app.models", fromlist=["User"]).User, buyer.user_id)
    denied = client.get("/api/v1/procurement/purchase-orders", headers=auth_header(buyer_user))
    assert denied.status_code == 403


def test_quote_minimum_quantity_and_supplier_match_are_validated(
    client, db_session, make_user, auth_header
):
    staff = make_user(UserRole.factory_staff)
    supplier, material = _procurement_setup(db_session)
    quote = client.post(
        "/api/v1/procurement/quotations",
        headers=auth_header(staff),
        json={
            "supplier_id": supplier.id, "quotation_number": "SUP-Q-MOQ",
            "lines": [{
                "material_id": material.id, "unit_price": 9,
                "minimum_order_quantity": 10,
            }],
        },
    )
    assert quote.status_code == 201, quote.text
    po = client.post(
        "/api/v1/procurement/purchase-orders",
        headers=auth_header(staff),
        json={
            "supplier_id": supplier.id, "quotation_id": quote.json()["id"],
            "lines": [{
                "material_id": material.id,
                "quotation_line_id": quote.json()["lines"][0]["id"],
                "ordered_quantity": 5, "unit_price": 9,
            }],
        },
    )
    assert po.status_code == 422

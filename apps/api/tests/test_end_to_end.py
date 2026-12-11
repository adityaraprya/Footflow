from datetime import datetime, timezone

from app.models import OrderStatus, Product, UserRole


def test_buyer_to_delivery_manufacturing_lifecycle(
    client, db_session, make_user, make_buyer, auth_header
):
    """Exercise the connected order, production, QC and shipment workflow."""
    buyer_user, buyer = make_buyer("e2e-footflow-buyer")
    factory_user = make_user(UserRole.factory_staff)
    buyer_headers = auth_header(buyer_user)
    factory_headers = auth_header(factory_user)

    product = Product(
        sku="E2E-CLASSIC-01",
        name="Classic Leather Oxford",
        category="formal",
    )
    db_session.add(product)
    db_session.commit()
    db_session.refresh(product)

    submitted = client.post(
        "/api/v1/orders",
        headers=buyer_headers,
        json={
            "requested_delivery_date": "2027-02-15T00:00:00Z",
            "notes": "End-to-end acceptance order",
            "items": [{
                "product_id": product.id,
                "description": "Classic leather oxford",
                "colour": "Black",
                "leather_specification": "Full-grain leather",
                "sole_specification": "Rubber",
                "quantity_pairs": 2,
                "size_breakdown": {"7": 1, "8": 1},
                "customization_notes": "Standard finish",
            }],
        },
    )
    assert submitted.status_code == 201, submitted.text
    order_id = submitted.json()["id"]
    assert submitted.json()["status"] == OrderStatus.submitted.value

    approved = client.patch(
        f"/api/v1/orders/{order_id}/review",
        headers=factory_headers,
        json={
            "status": "approved",
            "committed_delivery_date": "2027-02-15T00:00:00Z",
            "review_note": "Capacity confirmed",
        },
    )
    assert approved.status_code == 200, approved.text
    assert approved.json()["status"] == OrderStatus.approved.value

    generated = client.post(
        f"/api/v1/production/orders/{order_id}/generate-pairs",
        headers=factory_headers,
    )
    assert generated.status_code == 200, generated.text
    pairs = generated.json()
    assert len(pairs) == 2

    checklist = client.post(
        f"/api/v1/quality/products/{product.id}/checklist",
        headers=factory_headers,
        json={
            "code": "FINAL-01",
            "label": "Final appearance and construction inspection",
            "is_required": True,
        },
    )
    assert checklist.status_code == 201, checklist.text
    checklist_id = checklist.json()["id"]

    for pair in pairs:
        started = client.post(
            f"/api/v1/production/pairs/{pair['pair_code']}/events",
            headers=factory_headers,
            json={"stage": "finishing", "event_type": "stage_update"},
        )
        assert started.status_code == 201, started.text

        inspected = client.post(
            f"/api/v1/quality/pairs/{pair['pair_code']}/inspections",
            headers=factory_headers,
            json={
                "outcome": "pass",
                "results": [{
                    "checklist_item_id": checklist_id,
                    "result": "pass",
                }],
            },
        )
        assert inspected.status_code == 201, inspected.text

        packed = client.post(
            f"/api/v1/production/pairs/{pair['pair_code']}/events",
            headers=factory_headers,
            json={"stage": "packing", "event_type": "packed"},
        )
        assert packed.status_code == 201, packed.text

    shipped = client.post(
        f"/api/v1/shipments/orders/{order_id}",
        headers=factory_headers,
        json={
            "pair_codes": [pair["pair_code"] for pair in pairs],
            "carrier": "Footflow Test Logistics",
            "tracking_number": "FF-E2E-0001",
        },
    )
    assert shipped.status_code == 201, shipped.text
    shipment_id = shipped.json()["id"]
    assert len(shipped.json()["pairs"]) == 2

    buyer_shipments = client.get("/api/v1/shipments", headers=buyer_headers)
    assert buyer_shipments.status_code == 200
    assert [row["id"] for row in buyer_shipments.json()] == [shipment_id]

    delivered = client.post(
        f"/api/v1/shipments/{shipment_id}/events",
        headers=factory_headers,
        json={
            "event_code": "delivered",
            "description": "Buyer confirmed delivery",
            "location": "Buyer receiving dock",
            "occurred_at": datetime(2027, 2, 14, tzinfo=timezone.utc).isoformat(),
        },
    )
    assert delivered.status_code == 200, delivered.text
    assert delivered.json()["status"] == "delivered"

    buyer_order = client.get(
        f"/api/v1/orders/{order_id}",
        headers=buyer_headers,
    )
    assert buyer_order.status_code == 200
    assert buyer_order.json()["status"] == OrderStatus.completed.value

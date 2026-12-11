from datetime import datetime, timezone

from app.models import (
    OrderStatus, PairStatus, PairUnit, Product, Shipment, ShipmentPair,
    ShipmentTrackingEvent, UserRole,
)


def _packed_order(db_session, make_buyer, make_order):
    _, buyer = make_buyer("dispatch-buyer")
    product = Product(sku="SHIP-SHOE-01", name="Shipment Test Shoe", category="formal")
    db_session.add(product)
    db_session.flush()
    order = make_order(buyer, OrderStatus.in_production)
    order.items[0].product_id = product.id
    pairs = [
        PairUnit(order_item_id=order.items[0].id, pair_code="FFP-SHIP-000001", size="7", status=PairStatus.packed),
        PairUnit(order_item_id=order.items[0].id, pair_code="FFP-SHIP-000002", size="8", status=PairStatus.packed),
    ]
    db_session.add_all(pairs)
    db_session.commit()
    return order, pairs, buyer


def test_dispatch_partial_shipments_and_delivery_complete_order(
    client, db_session, make_user, make_buyer, make_order, auth_header
):
    staff = make_user(UserRole.factory_staff)
    order, pairs, _ = _packed_order(db_session, make_buyer, make_order)
    headers = auth_header(staff)

    first = client.post(
        f"/api/v1/shipments/orders/{order.id}",
        headers=headers,
        json={
            "pair_codes": [pairs[0].pair_code],
            "carrier": "Footflow Logistics",
            "tracking_number": "TRACK-1001",
            "dispatch_reference": "DC-1001",
        },
    )
    assert first.status_code == 201, first.text
    first_data = first.json()
    assert first_data["status"] == "dispatched"
    assert first_data["pairs"][0]["pair_code"] == pairs[0].pair_code
    assert db_session.get(PairUnit, pairs[0].id).status == PairStatus.dispatched
    db_session.refresh(order)
    assert order.status == OrderStatus.partially_dispatched

    duplicate = client.post(
        f"/api/v1/shipments/orders/{order.id}",
        headers=headers,
        json={"pair_codes": [pairs[0].pair_code], "carrier": "Other Carrier"},
    )
    assert duplicate.status_code == 409

    delivered_first = client.post(
        f"/api/v1/shipments/{first_data['id']}/events",
        headers=headers,
        json={"event_code": "delivered", "description": "Delivered to buyer warehouse", "location": "Agra"},
    )
    assert delivered_first.status_code == 200, delivered_first.text
    assert delivered_first.json()["status"] == "delivered"
    db_session.refresh(order)
    assert order.status == OrderStatus.partially_dispatched

    second = client.post(
        f"/api/v1/shipments/orders/{order.id}",
        headers=headers,
        json={"pair_codes": [pairs[1].pair_code], "carrier": "Footflow Logistics"},
    )
    assert second.status_code == 201, second.text
    second_data = second.json()
    delivered_second = client.post(
        f"/api/v1/shipments/{second_data['id']}/events",
        headers=headers,
        json={"event_code": "delivered", "description": "Final pair delivered"},
    )
    assert delivered_second.status_code == 200
    db_session.refresh(order)
    assert order.status == OrderStatus.completed


def test_shipment_requires_packed_pairs_and_buyer_scope(
    client, db_session, make_user, make_buyer, make_order, auth_header
):
    staff = make_user(UserRole.admin)
    order, pairs, buyer = _packed_order(db_session, make_buyer, make_order)
    pairs[1].status = PairStatus.passed
    db_session.commit()
    headers = auth_header(staff)

    rejected = client.post(
        f"/api/v1/shipments/orders/{order.id}",
        headers=headers,
        json={"pair_codes": [pairs[1].pair_code], "carrier": "Footflow Logistics"},
    )
    assert rejected.status_code == 409

    created = client.post(
        f"/api/v1/shipments/orders/{order.id}",
        headers=headers,
        json={"pair_codes": [pairs[0].pair_code], "carrier": "Footflow Logistics"},
    )
    assert created.status_code == 201

    buyer_user = db_session.query(type(buyer.user)).filter_by(id=buyer.user_id).one()
    buyer_headers = auth_header(buyer_user)
    own = client.get("/api/v1/shipments", headers=buyer_headers)
    assert own.status_code == 200
    assert len(own.json()) == 1

    _, other_buyer = make_buyer("shipment-other-buyer")
    other_user = db_session.query(type(buyer.user)).filter_by(id=other_buyer.user_id).one()
    foreign = client.get(f"/api/v1/shipments/{created.json()['id']}", headers=auth_header(other_user))
    assert foreign.status_code == 404


def test_tracking_transition_rejects_updates_after_delivery(
    client, db_session, make_user, make_buyer, make_order, auth_header
):
    staff = make_user(UserRole.factory_staff)
    order, pairs, _ = _packed_order(db_session, make_buyer, make_order)
    created = client.post(
        f"/api/v1/shipments/orders/{order.id}",
        headers=auth_header(staff),
        json={"pair_codes": [pairs[0].pair_code], "carrier": "Courier"},
    )
    shipment_id = created.json()["id"]
    delivered = client.post(
        f"/api/v1/shipments/{shipment_id}/events",
        headers=auth_header(staff),
        json={"event_code": "delivered", "description": "Delivered"},
    )
    assert delivered.status_code == 200
    late = client.post(
        f"/api/v1/shipments/{shipment_id}/events",
        headers=auth_header(staff),
        json={"event_code": "in_transit", "description": "Late scan"},
    )
    assert late.status_code == 409

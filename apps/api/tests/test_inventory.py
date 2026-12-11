from app.models import Material, OrderStatus, StockMovement, UserRole


def test_receipt_reservation_and_partial_issue_flow(
    client, db_session, make_user, make_buyer, make_order, auth_header
):
    staff = make_user(UserRole.factory_staff)
    _, buyer = make_buyer("inventory-buyer")
    order = make_order(buyer, OrderStatus.approved)
    headers = auth_header(staff)

    created = client.post("/api/v1/inventory/materials", headers=headers, json={
        "sku": "LEATHER-BLK-01",
        "name": "Black full-grain leather",
        "category": "leather",
        "unit": "sq_ft",
        "reorder_level": 2,
    })
    assert created.status_code == 201
    material_id = created.json()["id"]

    receipt = client.post("/api/v1/inventory/receipts", headers=headers, json={
        "material_id": material_id, "quantity": 10, "unit_cost": 4.5,
    })
    assert receipt.status_code == 201

    reservation = client.post("/api/v1/inventory/reservations", headers=headers, json={
        "material_id": material_id, "order_id": order.id, "quantity": 6,
    })
    assert reservation.status_code == 201
    reservation_id = reservation.json()["id"]

    stock = client.get("/api/v1/inventory/stock", headers=headers).json()[0]
    assert stock["on_hand"] == 10
    assert stock["reserved"] == 6
    assert stock["available"] == 4

    issue = client.post("/api/v1/inventory/issues", headers=headers, json={
        "reservation_id": reservation_id, "quantity": 2,
    })
    assert issue.status_code == 201

    stock = client.get("/api/v1/inventory/stock", headers=headers).json()[0]
    assert stock["on_hand"] == 8
    assert stock["reserved"] == 4
    assert stock["available"] == 4

    assert db_session.query(StockMovement).count() == 2


def test_reservation_cannot_exceed_available_stock(
    client, make_user, make_buyer, make_order, auth_header
):
    staff = make_user(UserRole.admin)
    _, buyer = make_buyer("stock-limit-buyer")
    order = make_order(buyer, OrderStatus.approved)
    headers = auth_header(staff)
    material = client.post("/api/v1/inventory/materials", headers=headers, json={
        "sku": "SOLE-01", "name": "Rubber sole", "category": "sole", "unit": "pair",
    }).json()
    client.post("/api/v1/inventory/receipts", headers=headers, json={
        "material_id": material["id"], "quantity": 3,
    })

    response = client.post("/api/v1/inventory/reservations", headers=headers, json={
        "material_id": material["id"], "order_id": order.id, "quantity": 4,
    })
    assert response.status_code == 409

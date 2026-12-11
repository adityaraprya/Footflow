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


def test_bom_readiness_and_automatic_reservation_are_idempotent(
    client, db_session, make_user, make_buyer, make_order, auth_header
):
    from app.models import Product, ProductBillOfMaterial

    staff = make_user(UserRole.factory_staff)
    _, buyer = make_buyer("bom-reserve-buyer")
    order = make_order(buyer, OrderStatus.approved)
    product = Product(sku="BOM-SHOE-01", name="BOM Shoe", category="formal")
    material = Material(sku="BOM-LEATHER-01", name="Upper leather", category="leather", unit="sq_ft")
    db_session.add_all([product, material])
    db_session.flush()
    order.items[0].product_id = product.id
    db_session.add(ProductBillOfMaterial(
        product_id=product.id, material_id=material.id,
        quantity_per_pair=2, wastage_percent=10,
    ))
    db_session.commit()
    headers = auth_header(staff)

    client.post("/api/v1/inventory/receipts", headers=headers, json={
        "material_id": material.id, "quantity": 20,
    })
    readiness = client.get(f"/api/v1/inventory/orders/{order.id}/material-readiness", headers=headers)
    assert readiness.status_code == 200
    row = readiness.json()["materials"][0]
    assert row["required_quantity"] == 4.4
    assert row["to_reserve"] == 4.4
    assert row["ready"] is True

    first = client.post(f"/api/v1/inventory/orders/{order.id}/reserve-bom", headers=headers)
    assert first.status_code == 200
    assert first.json()["created_count"] == 1
    second = client.post(f"/api/v1/inventory/orders/{order.id}/reserve-bom", headers=headers)
    assert second.status_code == 200
    assert second.json()["created_count"] == 0
    assert second.json()["idempotent"] is True


def test_bom_reservation_is_all_or_nothing_when_material_is_short(
    client, db_session, make_user, make_buyer, make_order, auth_header
):
    from app.models import Product, ProductBillOfMaterial

    staff = make_user(UserRole.admin)
    _, buyer = make_buyer("bom-short-buyer")
    order = make_order(buyer, OrderStatus.approved)
    product = Product(sku="BOM-SHOE-02", name="Short stock shoe", category="formal")
    leather = Material(sku="BOM-LEATHER-02", name="Leather", category="leather", unit="sq_ft")
    sole = Material(sku="BOM-SOLE-02", name="Sole", category="sole", unit="pair")
    db_session.add_all([product, leather, sole])
    db_session.flush()
    order.items[0].product_id = product.id
    db_session.add_all([
        ProductBillOfMaterial(product_id=product.id, material_id=leather.id, quantity_per_pair=1, wastage_percent=0),
        ProductBillOfMaterial(product_id=product.id, material_id=sole.id, quantity_per_pair=1, wastage_percent=0),
    ])
    db_session.commit()
    headers = auth_header(staff)
    client.post("/api/v1/inventory/receipts", headers=headers, json={"material_id": leather.id, "quantity": 50})
    client.post("/api/v1/inventory/receipts", headers=headers, json={"material_id": sole.id, "quantity": 1})

    response = client.post(f"/api/v1/inventory/orders/{order.id}/reserve-bom", headers=headers)
    assert response.status_code == 409
    assert "shortages" in response.json()["detail"]
    reservations = client.get(f"/api/v1/inventory/reservations?order_id={order.id}", headers=headers)
    assert reservations.status_code == 200
    assert reservations.json() == []

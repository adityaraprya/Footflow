from decimal import Decimal

from app.models import (
    Material, OrderCostEntry, Product, ProductBillOfMaterial, ProductionPlan,
    StockMovement, UserRole,
)


def test_order_costing_estimates_actual_cost_and_margin(
    client, db_session, make_user, make_buyer, make_order, auth_header
):
    admin = make_user(UserRole.admin)
    staff = make_user(UserRole.factory_staff)
    _, buyer = make_buyer("costing-buyer")
    order = make_order(buyer)
    product = Product(sku="COST-OXFORD", name="Costing Oxford", category="formal")
    material = Material(sku="COST-LEATHER", name="Leather", category="leather", unit="sq_ft")
    db_session.add_all([product, material])
    db_session.flush()
    order.items[0].product_id = product.id
    db_session.add(ProductBillOfMaterial(
        product_id=product.id, material_id=material.id,
        quantity_per_pair=Decimal("1"), wastage_percent=Decimal("10"),
    ))
    db_session.add_all([
        StockMovement(material_id=material.id, movement_type="receipt", quantity_delta=Decimal("5"), unit_cost=Decimal("10")),
        StockMovement(material_id=material.id, movement_type="receipt", quantity_delta=Decimal("5"), unit_cost=Decimal("20")),
    ])
    db_session.add(ProductionPlan(
        order_item_id=order.items[0].id,
        planned_start_at=__import__("datetime").datetime(2027, 1, 5, 9),
        planned_end_at=__import__("datetime").datetime(2027, 1, 6, 17),
        estimated_labor_minutes=Decimal("120"),
        status="planned",
    ))
    db_session.commit()

    assumptions = client.put(
        "/api/v1/costing/assumptions", headers=auth_header(admin),
        json={"currency": "INR", "labour_rate_per_hour": 600, "overhead_per_pair": 5},
    )
    assert assumptions.status_code == 200, assumptions.text

    reservation = client.post(
        "/api/v1/inventory/reservations", headers=auth_header(staff),
        json={"material_id": material.id, "order_id": order.id, "quantity": 2.2},
    )
    assert reservation.status_code == 201, reservation.text
    issue = client.post(
        "/api/v1/inventory/issues", headers=auth_header(staff),
        json={"reservation_id": reservation.json()["id"], "quantity": 2.2},
    )
    assert issue.status_code == 201, issue.text
    assert Decimal(str(issue.json()["unit_cost"])) == Decimal("15")

    price = client.patch(
        f"/api/v1/costing/orders/{order.id}/items/{order.items[0].id}/selling-price",
        headers=auth_header(admin), json={"selling_price_per_pair": 1000},
    )
    assert price.status_code == 200, price.text

    labour = client.post(
        f"/api/v1/costing/orders/{order.id}/entries", headers=auth_header(staff),
        json={"cost_type": "direct_labor", "description": "Assembly labour", "labour_minutes": 60},
    )
    assert labour.status_code == 201, labour.text
    overhead = client.post(
        f"/api/v1/costing/orders/{order.id}/entries", headers=auth_header(staff),
        json={"cost_type": "overhead", "description": "Factory utilities", "amount": 8},
    )
    assert overhead.status_code == 201, overhead.text

    report = client.get(f"/api/v1/costing/orders/{order.id}/report", headers=auth_header(staff))
    assert report.status_code == 200, report.text
    data = report.json()
    assert data["estimated_total_cost"] == 1243
    assert data["actual_known_cost"] == 641
    assert data["revenue"] == 2000
    assert data["gross_profit_on_known_cost"] == 1359
    assert data["gross_margin_percent_on_known_cost"] == 67.95
    assert data["material_cost_complete"] is True

    rows = client.get("/api/v1/costing/profitability", headers=auth_header(staff))
    assert rows.status_code == 200
    row = next(item for item in rows.json() if item["order_id"] == order.id)
    assert row["gross_profit"] == 1359


def test_costing_admin_controls_and_buyer_denial(
    client, make_user, make_buyer, make_order, auth_header
):
    staff = make_user(UserRole.factory_staff)
    buyer_user, buyer = make_buyer("costing-private-buyer")
    order = make_order(buyer)

    forbidden_assumptions = client.put(
        "/api/v1/costing/assumptions", headers=auth_header(staff),
        json={"currency": "INR", "labour_rate_per_hour": 500, "overhead_per_pair": 5},
    )
    assert forbidden_assumptions.status_code == 403

    forbidden_price = client.patch(
        f"/api/v1/costing/orders/{order.id}/items/{order.items[0].id}/selling-price",
        headers=auth_header(staff), json={"selling_price_per_pair": 500},
    )
    assert forbidden_price.status_code == 403

    buyer_report = client.get(
        f"/api/v1/costing/orders/{order.id}/report", headers=auth_header(buyer_user)
    )
    assert buyer_report.status_code == 403

    buyer_profit = client.get("/api/v1/costing/profitability", headers=auth_header(buyer_user))
    assert buyer_profit.status_code == 403


def test_cost_entry_requires_correct_fields_and_order_item_scope(
    client, db_session, make_user, make_buyer, make_order, auth_header
):
    staff = make_user(UserRole.factory_staff)
    _, buyer = make_buyer("costing-validation")
    order = make_order(buyer)

    missing_minutes = client.post(
        f"/api/v1/costing/orders/{order.id}/entries", headers=auth_header(staff),
        json={"cost_type": "direct_labor", "description": "Labour"},
    )
    assert missing_minutes.status_code == 422

    wrong_item = client.post(
        f"/api/v1/costing/orders/{order.id}/entries", headers=auth_header(staff),
        json={"order_item_id": "not-an-item", "cost_type": "overhead", "description": "Utilities", "amount": 5},
    )
    assert wrong_item.status_code == 404

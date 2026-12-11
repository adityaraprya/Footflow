from datetime import datetime, timezone

from app.models import Material, Product, UserRole


def test_bom_requirements_and_order_item_plan(
    client, db_session, make_user, make_buyer, make_order, auth_header
):
    staff = make_user(UserRole.factory_staff)
    _, buyer = make_buyer("planning-buyer")
    order = make_order(buyer)
    product = Product(sku="OXFORD-001", name="Classic Oxford", category="formal")
    material = Material(sku="LEATHER-001", name="Upper leather", category="leather", unit="sq_ft")
    db_session.add_all([product, material])
    db_session.flush()
    order.items[0].product_id = product.id
    db_session.commit()
    headers = auth_header(staff)

    stage = client.post(f"/api/v1/planning/products/{product.id}/routing/stages", headers=headers, json={
        "stage_code": "cutting", "stage_name": "Upper cutting", "sequence": 1,
        "estimated_minutes_per_pair": 10,
    })
    assert stage.status_code == 201

    stage = client.post(f"/api/v1/planning/products/{product.id}/routing/stages", headers=headers, json={
        "stage_code": "stitching", "stage_name": "Upper stitching", "sequence": 2,
        "estimated_minutes_per_pair": 5,
    })
    assert stage.status_code == 201

    bom = client.post(f"/api/v1/planning/products/{product.id}/bom", headers=headers, json={
        "material_id": material.id, "quantity_per_pair": 1.5, "wastage_percent": 10,
    })
    assert bom.status_code == 201

    requirements = client.get(f"/api/v1/planning/orders/{order.id}/requirements", headers=headers)
    assert requirements.status_code == 200
    data = requirements.json()
    assert data["items"][0]["estimated_labor_minutes"] == 30
    assert data["materials"][0]["required_quantity"] == 3.3

    plans = client.post(f"/api/v1/planning/orders/{order.id}/plans", headers=headers, json={
        "planned_start_at": "2027-01-05T09:00:00Z",
        "planned_end_at": "2027-01-10T17:00:00Z",
        "notes": "First production slot",
    })
    assert plans.status_code == 201
    assert len(plans.json()) == 1
    assert plans.json()[0]["estimated_labor_minutes"] == 30

    duplicate = client.post(f"/api/v1/planning/orders/{order.id}/plans", headers=headers, json={
        "planned_start_at": "2027-01-05T09:00:00Z",
        "planned_end_at": "2027-01-10T17:00:00Z",
    })
    assert duplicate.status_code == 409


def test_buyer_cannot_access_production_planning(client, make_user, auth_header):
    buyer = make_user(UserRole.buyer)
    response = client.get("/api/v1/planning/products/any-id/configuration", headers=auth_header(buyer))
    assert response.status_code == 403

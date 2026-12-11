from app.models import (
    OrderStatus, PairStatus, Product, QualityChecklistItem, UserRole,
)


def _pair_and_product(db_session, make_buyer, make_order, staff, client, auth_header):
    _, buyer = make_buyer("quality-check-buyer")
    product = Product(sku="QC-SHOE-01", name="QC Leather Shoe", category="formal")
    db_session.add(product)
    db_session.flush()
    order = make_order(buyer, OrderStatus.approved)
    order.items[0].product_id = product.id
    db_session.flush()
    headers = auth_header(staff)
    generated = client.post(
        f"/api/v1/production/orders/{order.id}/generate-pairs",
        headers=headers,
    )
    assert generated.status_code == 200
    pair = generated.json()[0]
    pair_code = pair["pair_code"]
    started = client.post(f"/api/v1/production/pairs/{pair_code}/events", headers=headers, json={"stage": "cutting", "event_type": "stage_update"})
    assert started.status_code == 201
    return product, pair, headers


def test_quality_checklist_and_inspection_gate(client, db_session, make_user, make_buyer, make_order, auth_header):
    staff = make_user(UserRole.factory_staff)
    product, pair, headers = _pair_and_product(db_session, make_buyer, make_order, staff, client, auth_header)
    item = QualityChecklistItem(product_id=product.id, code="STITCH-01", label="Stitching is even", is_required=True)
    db_session.add(item)
    db_session.commit()

    missing = client.post(
        f"/api/v1/quality/pairs/{pair['pair_code']}/inspections",
        headers=headers,
        json={"outcome": "pass", "results": []},
    )
    assert missing.status_code == 422, missing.text

    inspection = client.post(
        f"/api/v1/quality/pairs/{pair['pair_code']}/inspections",
        headers=headers,
        json={"outcome": "pass", "results": [{"checklist_item_id": item.id, "result": "pass"}]},
    )
    assert inspection.status_code == 201
    assert inspection.json()["outcome"] == "pass"
    assert len(inspection.json()["results"]) == 1


def test_failed_inspection_records_defect_and_reinspection_can_pass(
    client, db_session, make_user, make_buyer, make_order, auth_header
):
    staff = make_user(UserRole.admin)
    product, pair, headers = _pair_and_product(db_session, make_buyer, make_order, staff, client, auth_header)
    checklist = QualityChecklistItem(product_id=product.id, code="SOLE-01", label="Sole bond secure")
    db_session.add(checklist)
    db_session.commit()

    failed = client.post(
        f"/api/v1/quality/pairs/{pair['pair_code']}/inspections",
        headers=headers,
        json={
            "outcome": "fail",
            "results": [{"checklist_item_id": checklist.id, "result": "fail", "notes": "Bond separation"}],
            "defects": [{
                "defect_code": "SOLE-DELAM",
                "category": "sole_bonding",
                "description": "Visible separation at heel edge",
                "severity": "major",
            }],
        },
    )
    assert failed.status_code == 201, failed.text
    assert failed.json()["defects"][0]["status"] == "open"

    timeline = client.get(f"/api/v1/production/pairs/{pair['pair_code']}", headers=headers)
    assert timeline.json()["status"] == PairStatus.quality_hold.value

    resolved = client.post(
        f"/api/v1/quality/defects/{failed.json()['defects'][0]['id']}/resolve",
        headers={**headers, "X-Request-ID": "defect-resolution-test-001"},
        json={"resolution_notes": "Sole rebonded and pressed; ready for reinspection"},
    )
    assert resolved.status_code == 200
    assert resolved.json()["status"] == "resolved"
    audit = client.get(
        f"/api/v1/audit/events?pair_id={pair['id']}&action=quality.defect.resolved",
        headers=headers,
    )
    assert audit.status_code == 200, audit.text
    assert audit.json()["items"][0]["before"]["status"] == "open"
    assert audit.json()["items"][0]["after"]["status"] == "resolved"
    assert audit.json()["items"][0]["request_id"] == "defect-resolution-test-001"

    passed = client.post(
        f"/api/v1/quality/pairs/{pair['pair_code']}/inspections",
        headers=headers,
        json={
            "outcome": "pass",
            "results": [{"checklist_item_id": checklist.id, "result": "pass"}],
        },
    )
    assert passed.status_code == 201
    timeline = client.get(f"/api/v1/production/pairs/{pair['pair_code']}", headers=headers)
    assert timeline.json()["status"] == PairStatus.passed.value

    history = client.get(f"/api/v1/quality/pairs/{pair['pair_code']}/history", headers=headers)
    assert history.status_code == 200
    assert len(history.json()) == 2
    metrics = client.get("/api/v1/quality/metrics", headers=headers)
    assert metrics.status_code == 200
    assert metrics.json()["total_inspections"] == 2
    assert metrics.json()["inspected_pairs"] == 1
    assert metrics.json()["first_pass_yield_percent"] == 0.0


def test_buyer_cannot_manage_quality_records(client, db_session, make_user, make_buyer, make_order, auth_header):
    buyer_user, _ = make_buyer("quality-buyer-denied")
    response = client.get("/api/v1/quality/metrics", headers=auth_header(buyer_user))
    assert response.status_code == 403

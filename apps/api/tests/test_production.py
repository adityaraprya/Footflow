from app.models import OrderStatus, UserRole


def test_pair_lifecycle_enforces_qc_before_pack_and_dispatch(
    client, make_user, make_buyer, make_order, auth_header
):
    staff = make_user(UserRole.factory_staff)
    _, buyer = make_buyer("production-buyer")
    order = make_order(buyer, OrderStatus.approved)
    headers = auth_header(staff)

    generated = client.post(
        f"/api/v1/production/orders/{order.id}/generate-pairs",
        headers=headers,
    )
    assert generated.status_code == 200
    assert len(generated.json()) == 2
    pair_code = generated.json()[0]["pair_code"]

    stage = client.post(
        f"/api/v1/production/pairs/{pair_code}/events",
        headers=headers,
        json={"stage": "cutting", "event_type": "stage_update"},
    )
    assert stage.status_code == 201

    wrong_qc_stage = client.post(
        f"/api/v1/production/pairs/{pair_code}/events",
        headers=headers,
        json={"stage": "finishing", "event_type": "quality_pass"},
    )
    assert wrong_qc_stage.status_code == 422

    qc = client.post(
        f"/api/v1/production/pairs/{pair_code}/events",
        headers=headers,
        json={"stage": "quality_control", "event_type": "quality_pass"},
    )
    assert qc.status_code == 201

    packed = client.post(
        f"/api/v1/production/pairs/{pair_code}/events",
        headers=headers,
        json={"stage": "packing", "event_type": "packed"},
    )
    assert packed.status_code == 201

    dispatched = client.post(
        f"/api/v1/production/pairs/{pair_code}/events",
        headers=headers,
        json={"stage": "dispatch", "event_type": "dispatched"},
    )
    assert dispatched.status_code == 201

    timeline = client.get(
        f"/api/v1/production/pairs/{pair_code}",
        headers=headers,
    )
    assert timeline.status_code == 200
    assert timeline.json()["status"] == "dispatched"
    assert len(timeline.json()["events"]) == 4


def test_cannot_pack_pair_before_quality_pass(
    client, make_user, make_buyer, make_order, auth_header
):
    staff = make_user(UserRole.admin)
    _, buyer = make_buyer("qc-gate-buyer")
    order = make_order(buyer, OrderStatus.approved)
    headers = auth_header(staff)
    pairs = client.post(
        f"/api/v1/production/orders/{order.id}/generate-pairs",
        headers=headers,
    ).json()

    response = client.post(
        f"/api/v1/production/pairs/{pairs[0]['pair_code']}/events",
        headers=headers,
        json={"stage": "packing", "event_type": "packed"},
    )
    assert response.status_code == 409


def test_pair_generation_is_idempotent_for_repeated_requests(
    client, make_user, make_buyer, make_order, auth_header
):
    staff = make_user(UserRole.factory_staff)
    _, buyer = make_buyer("pair-idempotency-buyer")
    order = make_order(buyer, OrderStatus.approved)
    headers = auth_header(staff)

    first = client.post(f"/api/v1/production/orders/{order.id}/generate-pairs", headers=headers)
    second = client.post(f"/api/v1/production/orders/{order.id}/generate-pairs", headers=headers)

    assert first.status_code == 200
    assert second.status_code == 200
    assert {pair["id"] for pair in first.json()} == {pair["id"] for pair in second.json()}


def test_pair_traceability_is_factory_only_and_attributes_stage_events(
    client, make_user, make_buyer, make_order, auth_header
):
    staff = make_user(UserRole.factory_staff)
    buyer_user, buyer = make_buyer("traceability-buyer")
    order = make_order(buyer, OrderStatus.approved)
    headers = auth_header(staff)
    pairs = client.post(
        f"/api/v1/production/orders/{order.id}/generate-pairs",
        headers=headers,
    ).json()
    pair_code = pairs[0]["pair_code"]

    event = client.post(
        f"/api/v1/production/pairs/{pair_code}/events",
        headers=headers,
        json={"stage": "cutting", "event_type": "stage_update", "notes": "Cut panels checked"},
    )
    assert event.status_code == 201

    trace = client.get(
        f"/api/v1/production/pairs/{pair_code}/traceability",
        headers=headers,
    )
    assert trace.status_code == 200, trace.text
    data = trace.json()
    assert data["pair_code"] == pair_code
    assert data["order_number"] == order.order_number
    assert data["events"][0]["stage"] == "cutting"
    assert data["events"][0]["recorded_by"] == staff.full_name
    assert data["events"][0]["notes"] == "Cut panels checked"
    assert data["material_movements"] == []
    assert data["shipments"] == []

    buyer_trace = client.get(
        f"/api/v1/production/pairs/{pair_code}/traceability",
        headers=auth_header(buyer_user),
    )
    assert buyer_trace.status_code == 403


def test_pair_stage_records_cannot_move_backwards(
    client, make_user, make_buyer, make_order, auth_header
):
    staff = make_user(UserRole.factory_staff)
    _, buyer = make_buyer("stage-order-buyer")
    order = make_order(buyer, OrderStatus.approved)
    headers = auth_header(staff)
    pairs = client.post(
        f"/api/v1/production/orders/{order.id}/generate-pairs",
        headers=headers,
    ).json()
    pair_code = pairs[0]["pair_code"]

    first = client.post(
        f"/api/v1/production/pairs/{pair_code}/events",
        headers=headers,
        json={"stage": "stitching", "event_type": "stage_update"},
    )
    assert first.status_code == 201
    backwards = client.post(
        f"/api/v1/production/pairs/{pair_code}/events",
        headers=headers,
        json={"stage": "cutting", "event_type": "stage_update"},
    )
    assert backwards.status_code == 409

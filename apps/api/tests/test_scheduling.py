from datetime import datetime, timezone

from app.models import (
    FactoryOperator, FactoryShift, Material, PairStatus, PairUnit, Product, ProductBillOfMaterial,
    ProductRouteStage, ProductionEvent, ProductionPlan, UserRole, Workstation, WorkstationSchedule,
)


def _configured_plan(db_session, make_buyer, make_order):
    _, buyer = make_buyer("schedule-buyer")
    order = make_order(buyer)
    product = Product(sku="SCHED-001", name="Schedule Oxford", category="formal")
    material = Material(sku="SCHED-MAT", name="Leather", category="leather", unit="sq_ft")
    db_session.add_all([product, material])
    db_session.flush()
    order.items[0].product_id = product.id
    db_session.add_all([
        ProductRouteStage(product_id=product.id, stage_code="cutting", stage_name="Cutting", sequence=1, estimated_minutes_per_pair=10),
        ProductBillOfMaterial(product_id=product.id, material_id=material.id, quantity_per_pair=1, wastage_percent=0),
    ])
    db_session.flush()
    plan = ProductionPlan(
        order_item_id=order.items[0].id,
        planned_start_at=datetime(2027, 1, 5, 0, tzinfo=timezone.utc),
        planned_end_at=datetime(2027, 1, 5, 13, tzinfo=timezone.utc),
        estimated_labor_minutes=20,
        status="planned",
    )
    db_session.add(plan)
    db_session.commit()
    return plan


def test_factory_schedule_enforces_shift_workstation_and_operator_conflicts(
    client, db_session, make_user, make_buyer, make_order, auth_header
):
    staff = make_user(UserRole.factory_staff)
    headers = auth_header(staff)
    plan = _configured_plan(db_session, make_buyer, make_order)
    workstation = client.post("/api/v1/scheduling/workstations", headers=headers, json={
        "code": "CUT-01", "name": "Cutting table 1", "department": "cutting", "parallel_capacity": 1,
    })
    assert workstation.status_code == 201, workstation.text
    workstation_id = workstation.json()["id"]
    operator = client.post("/api/v1/scheduling/operators", headers=headers, json={
        "employee_code": "EMP-001", "full_name": "Factory Operator", "skill_department": "cutting",
    })
    assert operator.status_code == 201, operator.text
    operator_id = operator.json()["id"]
    shift = client.post("/api/v1/scheduling/shifts", headers=headers, json={
        "name": "Day", "weekday": 1, "start_time": "08:00", "end_time": "17:00",
    })
    assert shift.status_code == 201, shift.text

    first = client.post("/api/v1/scheduling/schedule", headers=headers, json={
        "production_plan_id": plan.id, "workstation_id": workstation_id, "operator_id": operator_id,
        "stage_code": "cutting", "starts_at": "2027-01-05T03:30:00Z", "ends_at": "2027-01-05T05:30:00Z",
    })
    assert first.status_code == 201, first.text

    workstation_conflict = client.post("/api/v1/scheduling/schedule", headers=headers, json={
        "production_plan_id": plan.id, "workstation_id": workstation_id,
        "stage_code": "cutting", "starts_at": "2027-01-05T04:30:00Z", "ends_at": "2027-01-05T06:30:00Z",
    })
    assert workstation_conflict.status_code == 409

    second_ws = client.post("/api/v1/scheduling/workstations", headers=headers, json={
        "code": "CUT-02", "name": "Cutting table 2", "department": "cutting",
    }).json()
    operator_conflict = client.post("/api/v1/scheduling/schedule", headers=headers, json={
        "production_plan_id": plan.id, "workstation_id": second_ws["id"], "operator_id": operator_id,
        "stage_code": "cutting", "starts_at": "2027-01-05T04:30:00Z", "ends_at": "2027-01-05T06:30:00Z",
    })
    assert operator_conflict.status_code == 409

    outside_shift = client.post("/api/v1/scheduling/schedule", headers=headers, json={
        "production_plan_id": plan.id, "workstation_id": second_ws["id"],
        "stage_code": "cutting", "starts_at": "2027-01-05T11:30:00Z", "ends_at": "2027-01-05T12:30:00Z",
    })
    assert outside_shift.status_code == 409

    listed = client.get("/api/v1/scheduling/schedule", headers=headers)
    assert listed.status_code == 200
    assert len(listed.json()) == 1


def test_buyer_cannot_access_factory_scheduling(client, make_user, auth_header):
    buyer = make_user(UserRole.buyer)
    response = client.get("/api/v1/scheduling/workstations", headers=auth_header(buyer))
    assert response.status_code == 403


def test_capacity_snapshot_reports_shift_based_workstation_and_operator_utilization(
    client, db_session, make_user, make_buyer, make_order, auth_header
):
    staff = make_user(UserRole.factory_staff)
    headers = auth_header(staff)
    plan = _configured_plan(db_session, make_buyer, make_order)
    workstation = Workstation(code="CAP-CUT", name="Capacity cutting table", department="cutting", parallel_capacity=2)
    operator = FactoryOperator(employee_code="CAP-EMP", full_name="Capacity Operator", skill_department="cutting")
    shift = FactoryShift(name="Capacity day", weekday=1, start_time="08:00", end_time="17:00")
    db_session.add_all([workstation, operator, shift])
    db_session.commit()

    created = client.post("/api/v1/scheduling/schedule", headers=headers, json={
        "production_plan_id": plan.id, "workstation_id": workstation.id, "operator_id": operator.id,
        "stage_code": "cutting", "starts_at": "2027-01-05T03:30:00Z", "ends_at": "2027-01-05T05:30:00Z",
    })
    assert created.status_code == 201, created.text

    response = client.get(
        "/api/v1/scheduling/capacity?starts_from=2027-01-05T00:00:00Z&ends_before=2027-01-06T00:00:00Z",
        headers=headers,
    )
    assert response.status_code == 200, response.text
    result = response.json()
    assert result["workstation_count"] == 1
    assert result["operator_count"] == 1
    assert result["scheduled_blocks"] == 1
    assert result["workstation_capacity_hours"] == 18
    assert result["scheduled_workstation_hours"] == 2
    assert result["workstation_utilization_percent"] == 11.1
    assert result["operator_capacity_hours"] == 9
    assert result["assigned_operator_hours"] == 2
    assert result["operator_utilization_percent"] == 22.2
    assert result["departments"][0]["department"] == "cutting"


def test_buyer_cannot_access_capacity_snapshot(client, make_user, auth_header):
    buyer = make_user(UserRole.buyer)
    response = client.get("/api/v1/scheduling/capacity", headers=auth_header(buyer))
    assert response.status_code == 403


def test_execution_intelligence_compares_schedule_with_pair_stage_records(
    client, db_session, make_user, make_buyer, make_order, auth_header
):
    staff = make_user(UserRole.factory_staff)
    headers = auth_header(staff)
    plan = _configured_plan(db_session, make_buyer, make_order)
    item = db_session.get(__import__("app.models", fromlist=["OrderItem"]).OrderItem, plan.order_item_id)
    pairs = [
        PairUnit(order_item_id=item.id, pair_code="FFP-EXEC-000001", size="7", status=PairStatus.in_production),
        PairUnit(order_item_id=item.id, pair_code="FFP-EXEC-000002", size="8", status=PairStatus.in_production),
    ]
    workstation = Workstation(code="EXEC-CUT", name="Execution cutting table", department="cutting")
    db_session.add_all([*pairs, workstation])
    db_session.flush()
    db_session.add(WorkstationSchedule(
        production_plan_id=plan.id,
        workstation_id=workstation.id,
        stage_code="cutting",
        starts_at=datetime(2026, 1, 5, 8, tzinfo=timezone.utc),
        ends_at=datetime(2026, 1, 5, 10, tzinfo=timezone.utc),
        status="scheduled",
    ))
    db_session.add(ProductionEvent(
        pair_id=pairs[0].id,
        stage="cutting",
        event_type="stage_update",
        result="completed",
        occurred_at=datetime(2026, 1, 5, 9, tzinfo=timezone.utc),
    ))
    db_session.commit()

    response = client.get("/api/v1/production/execution", headers=headers)
    assert response.status_code == 200, response.text
    result = response.json()
    assert result["scheduled_stage_blocks"] == 1
    assert result["overdue_stage_blocks"] == 1
    assert result["overdue_pair_stage_gaps"] == 1
    block = result["blocks"][0]
    assert block["order_number"]
    assert block["stage_code"] == "cutting"
    assert block["target_pairs"] == 2
    assert block["pairs_with_stage_record"] == 1
    assert block["pairs_without_stage_record"] == 1
    assert block["status"] == "overdue"
    assert result["bottlenecks"] == [{"stage_code": "cutting", "unrecorded_pair_stage_count": 1}]


def test_buyer_cannot_access_production_execution_intelligence(client, make_user, auth_header):
    buyer = make_user(UserRole.buyer)
    response = client.get("/api/v1/production/execution", headers=auth_header(buyer))
    assert response.status_code == 403

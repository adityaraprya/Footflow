import io
import json
from datetime import datetime, timezone
from uuid import uuid4

import qrcode
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.db import get_db
from app.audit import record_audit
from app.dependencies import require_roles
from app.models import (
    Buyer, Order, OrderItem, OrderStatus, PairStatus, PairUnit,
    ProductionBatch, ProductionBatchPair, ProductionEvent, ProductionPlan,
    Material, PairDefect, QualityInspection, Shipment, ShipmentPair, ShipmentTrackingEvent,
    StockMovement, Workstation, WorkstationSchedule, User, UserRole,
)
from app.routers.orders import buyer_for_user
from app.schemas import (
    BatchCreate, BatchResponse, BuyerPairResponse, PairEventCreate,
    PairEventResponse, PairResponse,
)

router = APIRouter(prefix="/production", tags=["production"])
FACTORY_ROLES = (UserRole.admin, UserRole.factory_staff)
STANDARD_STAGES = ("material_preparation", "cutting", "skiving", "stitching", "lasting", "sole_attaching", "finishing", "quality_control", "packing", "dispatch")

def _pair_for_user(db: Session, pair_code: str, user: User, lock: bool = False) -> PairUnit:
    query = select(PairUnit).join(OrderItem).join(Order).where(PairUnit.pair_code == pair_code)
    if lock:
        query = query.with_for_update()
    if user.role == UserRole.buyer:
        buyer = db.scalar(select(Buyer).where(Buyer.user_id == user.id))
        if buyer is None:
            raise HTTPException(status_code=403, detail="Buyer profile is not linked to this account")
        query = query.where(Order.buyer_id == buyer.id)
    pair = db.scalar(query.options(selectinload(PairUnit.events)))
    if pair is None:
        raise HTTPException(status_code=404, detail="Pair not found")
    return pair

def _apply_status(pair: PairUnit, event_type: str) -> None:
    if event_type == "quality_hold":
        if pair.status != PairStatus.in_production:
            raise HTTPException(status_code=409, detail="Only an in-production pair can be placed on quality hold")
        pair.status = PairStatus.quality_hold
    elif event_type == "quality_pass":
        if pair.status not in (PairStatus.in_production, PairStatus.quality_hold):
            raise HTTPException(status_code=409, detail="A pair must be in production or quality hold before QC pass")
        pair.status = PairStatus.passed
    elif event_type == "packed":
        if pair.status != PairStatus.passed:
            raise HTTPException(status_code=409, detail="A pair must pass quality control before packing")
        pair.status = PairStatus.packed
    elif event_type == "dispatched":
        if pair.status != PairStatus.packed:
            raise HTTPException(status_code=409, detail="A pair must be packed before dispatch")
        pair.status = PairStatus.dispatched
    elif event_type == "rework":
        if pair.status != PairStatus.quality_hold:
            raise HTTPException(status_code=409, detail="Only a pair on quality hold can enter rework")
        pair.status = PairStatus.in_production
    elif event_type == "stage_update":
        if pair.status in (PairStatus.quality_hold, PairStatus.passed, PairStatus.packed, PairStatus.dispatched):
            raise HTTPException(status_code=409, detail="This pair cannot receive a standard stage update in its current status")
        pair.status = PairStatus.in_production


def _validate_stage_progression(db: Session, pair: PairUnit, stage: str) -> None:
    """Prevent pair-level standard stage records from moving backwards."""
    if stage not in STANDARD_STAGES:
        raise HTTPException(status_code=422, detail=f"Unknown stage. Allowed stages: {', '.join(STANDARD_STAGES)}")
    previous = db.scalars(
        select(ProductionEvent.stage).where(
            ProductionEvent.pair_id == pair.id,
            ProductionEvent.event_type == "stage_update",
        )
    ).all()
    if previous:
        last_index = max(STANDARD_STAGES.index(value) for value in previous if value in STANDARD_STAGES)
        if STANDARD_STAGES.index(stage) < last_index:
            raise HTTPException(status_code=409, detail="Production stage cannot move backwards; record rework through quality control")

@router.post("/orders/{order_id}/generate-pairs", response_model=list[PairResponse])
def generate_pairs(order_id: str, db: Session = Depends(get_db), user: User = Depends(require_roles(*FACTORY_ROLES))):
    order = db.scalar(select(Order).where(Order.id == order_id).with_for_update().options(selectinload(Order.items).selectinload(OrderItem.pairs)))
    if order is None:
        raise HTTPException(status_code=404, detail="Order not found")
    if order.status not in (OrderStatus.approved, OrderStatus.in_production):
        raise HTTPException(status_code=409, detail="Pairs can only be generated for an approved order")
    existing = [pair for item in order.items for pair in item.pairs]
    expected = sum(item.quantity_pairs for item in order.items)
    if existing:
        if len(existing) == expected:
            return existing
        raise HTTPException(status_code=409, detail="Partial pair generation detected; contact an administrator")
    created = []
    for item in order.items:
        sizes = json.loads(item.size_breakdown_json or "{}")
        if sum(sizes.values()) != item.quantity_pairs or any(int(qty) <= 0 for qty in sizes.values()):
            raise HTTPException(status_code=409, detail=f"Invalid size breakdown on order item {item.id}")
        for size, quantity in sizes.items():
            for _ in range(quantity):
                created.append(PairUnit(order_item_id=item.id, pair_code=f"FFP-{uuid4().hex[:12].upper()}", size=str(size), status=PairStatus.not_started))
    db.add_all(created)
    order.status = OrderStatus.in_production
    db.commit()
    for pair in created:
        db.refresh(pair)
    return created


@router.get("/orders/{order_id}/pairs", response_model=list[PairResponse])
def list_order_pairs(order_id: str, db: Session = Depends(get_db), user: User = Depends(require_roles(UserRole.admin, UserRole.factory_staff, UserRole.buyer))):
    query = select(PairUnit).join(OrderItem).join(Order).where(Order.id == order_id).order_by(PairUnit.size, PairUnit.pair_code)
    if user.role == UserRole.buyer:
        buyer = db.scalar(select(Buyer).where(Buyer.user_id == user.id))
        if buyer is None:
            raise HTTPException(status_code=403, detail="Buyer profile is not linked to this account")
        query = query.where(Order.buyer_id == buyer.id)
    order_exists = db.scalar(select(Order.id).where(Order.id == order_id))
    if order_exists is None:
        raise HTTPException(status_code=404, detail="Order not found")
    pairs = db.scalars(query).all()
    if user.role == UserRole.buyer and not pairs:
        # A buyer must not be able to distinguish another buyer's order from an unknown ID.
        owned_order = db.scalar(select(Order.id).where(Order.id == order_id, Order.buyer_id == buyer.id))
        if owned_order is None:
            raise HTTPException(status_code=404, detail="Order not found")
    return pairs

@router.get("/pairs/{pair_code}", response_model=BuyerPairResponse)
def get_pair_timeline(pair_code: str, db: Session = Depends(get_db), user: User = Depends(require_roles(UserRole.admin, UserRole.factory_staff, UserRole.buyer))):
    pair = _pair_for_user(db, pair_code, user)
    events = sorted(pair.events, key=lambda event: event.occurred_at)
    return BuyerPairResponse(pair_code=pair.pair_code, size=pair.size, status=pair.status.value, events=[
        PairEventResponse(id=e.id, stage=e.stage, event_type=e.event_type, result=e.result, occurred_at=e.occurred_at) for e in events
    ])


@router.get("/pairs/{pair_code}/traceability")
def pair_traceability(pair_code: str, db: Session = Depends(get_db), user: User = Depends(require_roles(*FACTORY_ROLES))):
    """Factory-only joined traceability record for one individually tracked pair."""
    pair = _pair_for_user(db, pair_code, user, lock=False)
    item = db.get(OrderItem, pair.order_item_id)
    order = db.get(Order, item.order_id)
    events = db.scalars(
        select(ProductionEvent).where(ProductionEvent.pair_id == pair.id)
        .order_by(ProductionEvent.occurred_at, ProductionEvent.id)
    ).all()
    actor_ids = {event.recorded_by for event in events if event.recorded_by}
    actors = {actor.id: actor.full_name for actor in db.scalars(select(User).where(User.id.in_(actor_ids))).all()} if actor_ids else {}
    inspections = db.scalars(
        select(QualityInspection).where(QualityInspection.pair_id == pair.id)
        .order_by(QualityInspection.inspected_at, QualityInspection.id)
    ).all()
    defects = db.scalars(
        select(PairDefect).where(PairDefect.pair_id == pair.id)
        .order_by(PairDefect.created_at, PairDefect.id)
    ).all()
    shipment_links = db.scalars(select(ShipmentPair).where(ShipmentPair.pair_id == pair.id)).all()
    shipments = []
    for link in shipment_links:
        shipment = db.get(Shipment, link.shipment_id)
        tracking = db.scalars(
            select(ShipmentTrackingEvent).where(ShipmentTrackingEvent.shipment_id == shipment.id)
            .order_by(ShipmentTrackingEvent.occurred_at, ShipmentTrackingEvent.id)
        ).all()
        shipments.append({
            "shipment_number": shipment.shipment_number,
            "carrier": shipment.carrier,
            "tracking_number": shipment.tracking_number,
            "status": shipment.status,
            "dispatched_at": shipment.dispatched_at,
            "delivered_at": shipment.delivered_at,
            "tracking_events": [{
                "event_code": event.event_code, "description": event.description,
                "location": event.location, "occurred_at": event.occurred_at,
            } for event in tracking],
        })
    movements = db.scalars(
        select(StockMovement, Material).join(Material, StockMovement.material_id == Material.id)
        .where(StockMovement.order_id == order.id)
        .order_by(StockMovement.created_at, StockMovement.id)
    ).all()
    return {
        "pair_code": pair.pair_code,
        "size": pair.size,
        "current_status": pair.status.value,
        "order_number": order.order_number,
        "order_item": item.description,
        "events": [{
            "id": event.id, "stage": event.stage, "event_type": event.event_type,
            "result": event.result, "notes": event.notes,
            "recorded_by": actors.get(event.recorded_by, "Former or unavailable user"),
            "recorded_by_id": event.recorded_by,
            "occurred_at": event.occurred_at, "batch_id": event.batch_id,
        } for event in events],
        "quality_inspections": [{
            "id": inspection.id, "outcome": inspection.outcome,
            "inspector_id": inspection.inspector_id, "notes": inspection.notes,
            "inspected_at": inspection.inspected_at,
        } for inspection in inspections],
        "defects": [{
            "id": defect.id, "code": defect.defect_code, "category": defect.category,
            "description": defect.description, "severity": defect.severity,
            "status": defect.status, "resolution_notes": defect.resolution_notes,
            "resolved_by": defect.resolved_by, "resolved_at": defect.resolved_at,
            "created_at": defect.created_at,
        } for defect in defects],
        "material_movements": [{
            "material_sku": material.sku, "material_name": material.name,
            "movement_type": movement.movement_type, "quantity_delta": float(movement.quantity_delta),
            "unit": material.unit, "reference": movement.reference,
            "created_at": movement.created_at,
        } for movement, material in movements],
        "shipments": shipments,
        "limitations": [
            "Material movements are shown at order level because inventory issue records are not currently linked to individual pair IDs.",
            "Defect resolution fields are mutable; a separate immutable resolution history is not yet available.",
            "Traceability records represent data entered in Footflow and are not independently verified physical evidence.",
        ],
    }

@router.post("/pairs/{pair_code}/events", response_model=PairEventResponse, status_code=status.HTTP_201_CREATED)
def record_pair_event(pair_code: str, payload: PairEventCreate, db: Session = Depends(get_db), user: User = Depends(require_roles(*FACTORY_ROLES))):
    if payload.stage not in STANDARD_STAGES:
        raise HTTPException(status_code=422, detail=f"Unknown stage. Allowed stages: {', '.join(STANDARD_STAGES)}")
    required_stage = {"quality_hold": "quality_control", "quality_pass": "quality_control", "packed": "packing", "dispatched": "dispatch"}.get(payload.event_type)
    if required_stage and payload.stage != required_stage:
        raise HTTPException(status_code=422, detail=f"{payload.event_type} events must be recorded at the {required_stage} stage")
    pair = _pair_for_user(db, pair_code, user, lock=True)
    if payload.event_type == "stage_update":
        _validate_stage_progression(db, pair, payload.stage)
    previous_status = pair.status.value
    _apply_status(pair, payload.event_type)
    event = ProductionEvent(pair_id=pair.id, stage=payload.stage, event_type=payload.event_type, result=payload.result, notes=payload.notes, recorded_by=user.id)
    db.add(event)
    db.flush()
    order_item = db.get(OrderItem, pair.order_item_id)
    order = db.get(Order, order_item.order_id)
    record_audit(
        db, action=f"production.{payload.event_type}.recorded",
        entity_type="production_event", entity_id=event.id,
        actor_id=user.id, order_id=order.id, pair_id=pair.id,
        before={"pair_status": previous_status},
        after={"pair_status": pair.status.value, "stage": payload.stage, "event_type": payload.event_type, "result": payload.result, "notes": payload.notes},
    )
    db.commit()
    db.refresh(event)
    return event

@router.post("/batches", response_model=BatchResponse, status_code=status.HTTP_201_CREATED)
def record_batch(payload: BatchCreate, db: Session = Depends(get_db), user: User = Depends(require_roles(*FACTORY_ROLES))):
    if payload.stage not in STANDARD_STAGES:
        raise HTTPException(status_code=422, detail=f"Unknown stage. Allowed stages: {', '.join(STANDARD_STAGES)}")
    if len(set(payload.pair_ids)) != len(payload.pair_ids):
        raise HTTPException(status_code=422, detail="Duplicate pair IDs are not allowed")
    pairs = db.scalars(select(PairUnit).where(PairUnit.id.in_(payload.pair_ids)).order_by(PairUnit.id).with_for_update()).all()
    if len(pairs) != len(payload.pair_ids):
        raise HTTPException(status_code=404, detail="One or more pairs were not found")
    required_stage = {"quality_hold": "quality_control", "quality_pass": "quality_control", "packed": "packing", "dispatched": "dispatch"}.get(payload.event_type)
    if required_stage and payload.stage != required_stage:
        raise HTTPException(status_code=422, detail=f"{payload.event_type} events must be recorded at the {required_stage} stage")
    batch = ProductionBatch(batch_code=f"FFB-{uuid4().hex[:10].upper()}", stage=payload.stage, notes=payload.notes, recorded_by=user.id)
    db.add(batch)
    db.flush()
    for pair in pairs:
        if payload.event_type == "stage_update":
            _validate_stage_progression(db, pair, payload.stage)
        _apply_status(pair, payload.event_type)
        db.add(ProductionBatchPair(batch_id=batch.id, pair_id=pair.id))
        event = ProductionEvent(pair_id=pair.id, batch_id=batch.id, stage=payload.stage, event_type=payload.event_type, notes=payload.notes, recorded_by=user.id)
        db.add(event)
        db.flush()
        order_item = db.get(OrderItem, pair.order_item_id)
        order = db.get(Order, order_item.order_id)
        record_audit(
            db, action=f"production.batch_{payload.event_type}.recorded",
            entity_type="production_event", entity_id=event.id,
            actor_id=user.id, order_id=order.id, pair_id=pair.id,
            after={"batch_id": batch.id, "batch_code": batch.batch_code, "stage": payload.stage, "event_type": payload.event_type, "pair_status": pair.status.value, "notes": payload.notes},
        )
    db.commit()
    db.refresh(batch)
    return BatchResponse(id=batch.id, batch_code=batch.batch_code, stage=batch.stage, status=batch.status, pair_count=len(pairs), occurred_at=batch.occurred_at)

@router.get("/qr/{pair_code}")
def pair_qr(pair_code: str, db: Session = Depends(get_db), user: User = Depends(require_roles(*FACTORY_ROLES))):
    pair = _pair_for_user(db, pair_code, user)
    image = qrcode.make(pair.pair_code)
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    buffer.seek(0)
    return StreamingResponse(buffer, media_type="image/png", headers={"Content-Disposition": f'inline; filename="{pair.pair_code}.png"'})


@router.get("/execution")
def execution_intelligence(
    db: Session = Depends(get_db),
    user: User = Depends(require_roles(*FACTORY_ROLES)),
):
    """Compare scheduled stage blocks with pair-level progress events recorded so far."""
    now = datetime.now(timezone.utc)
    rows = db.execute(
        select(WorkstationSchedule, ProductionPlan, OrderItem, Order, Workstation)
        .join(ProductionPlan, WorkstationSchedule.production_plan_id == ProductionPlan.id)
        .join(OrderItem, ProductionPlan.order_item_id == OrderItem.id)
        .join(Order, OrderItem.order_id == Order.id)
        .join(Workstation, WorkstationSchedule.workstation_id == Workstation.id)
        .where(
            WorkstationSchedule.status == "scheduled",
            Order.status.in_((OrderStatus.approved, OrderStatus.in_production, OrderStatus.partially_dispatched)),
        )
        .order_by(WorkstationSchedule.ends_at)
    ).all()

    item_ids = list({item.id for _, _, item, _, _ in rows})
    pairs_by_item: dict[str, list[PairUnit]] = {}
    if item_ids:
        for pair in db.scalars(select(PairUnit).where(PairUnit.order_item_id.in_(item_ids))).all():
            pairs_by_item.setdefault(pair.order_item_id, []).append(pair)

    pair_ids = [pair.id for values in pairs_by_item.values() for pair in values]
    events_by_stage: dict[tuple[str, str], list[datetime]] = {}
    if pair_ids:
        for event in db.scalars(select(ProductionEvent).where(ProductionEvent.pair_id.in_(pair_ids))).all():
            if event.event_type == "quality_hold":
                continue
            occurred = event.occurred_at
            if occurred.tzinfo is None:
                occurred = occurred.replace(tzinfo=timezone.utc)
            else:
                occurred = occurred.astimezone(timezone.utc)
            events_by_stage.setdefault((event.pair_id, event.stage), []).append(occurred)

    blocks = []
    overdue_pair_gaps = 0
    stage_gaps: dict[str, int] = {}
    for schedule, plan, item, order, workstation in rows:
        pairs = pairs_by_item.get(item.id, [])
        target = len(pairs)
        recorded_times = [
            timestamp
            for pair in pairs
            for timestamp in events_by_stage.get((pair.id, schedule.stage_code), [])
        ]
        recorded_pairs = len({
            pair.id for pair in pairs
            if events_by_stage.get((pair.id, schedule.stage_code))
        })
        starts = schedule.starts_at
        ends = schedule.ends_at
        if starts.tzinfo is None:
            starts = starts.replace(tzinfo=timezone.utc)
        else:
            starts = starts.astimezone(timezone.utc)
        if ends.tzinfo is None:
            ends = ends.replace(tzinfo=timezone.utc)
        else:
            ends = ends.astimezone(timezone.utc)
        remaining = max(target - recorded_pairs, 0)
        if recorded_pairs >= target and target > 0:
            execution_status = "recorded"
        elif ends < now:
            execution_status = "overdue"
        elif recorded_pairs:
            execution_status = "in_progress"
        else:
            execution_status = "scheduled"
        if execution_status == "overdue":
            overdue_pair_gaps += remaining
            stage_gaps[schedule.stage_code] = stage_gaps.get(schedule.stage_code, 0) + remaining
        blocks.append({
            "schedule_id": schedule.id,
            "order_id": order.id,
            "order_number": order.order_number,
            "order_item_id": item.id,
            "stage_code": schedule.stage_code,
            "workstation": workstation.name,
            "department": workstation.department,
            "starts_at": starts.isoformat(),
            "ends_at": ends.isoformat(),
            "target_pairs": target,
            "pairs_with_stage_record": recorded_pairs,
            "pairs_without_stage_record": remaining,
            "recording_coverage_percent": round(recorded_pairs / target * 100, 1) if target else None,
            "first_recorded_at": min(recorded_times).isoformat() if recorded_times else None,
            "last_recorded_at": max(recorded_times).isoformat() if recorded_times else None,
            "status": execution_status,
        })

    bottlenecks = [
        {"stage_code": stage, "unrecorded_pair_stage_count": count}
        for stage, count in sorted(stage_gaps.items(), key=lambda entry: (-entry[1], entry[0]))
    ]
    return {
        "generated_at": now.isoformat(),
        "scheduled_stage_blocks": len(blocks),
        "overdue_stage_blocks": sum(1 for block in blocks if block["status"] == "overdue"),
        "overdue_pair_stage_gaps": overdue_pair_gaps,
        "blocks": blocks,
        "bottlenecks": bottlenecks,
        "interpretation": "Progress reflects pair-stage events recorded in Footflow. Missing records are not proof that physical work has not occurred.",
    }

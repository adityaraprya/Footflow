from datetime import datetime, timezone
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db import get_db
from app.audit import record_audit
from app.dependencies import require_roles
from app.models import (
    Buyer, Order, OrderItem, OrderStatus, PairStatus, PairUnit,
    ProductionEvent, Shipment, ShipmentPair, ShipmentTrackingEvent,
    User, UserRole,
)
from app.routers.orders import buyer_for_user
from app.schemas import (
    ShipmentCreate, ShipmentEventCreate, ShipmentPairResponse,
    ShipmentResponse, ShipmentTrackingEventResponse,
)

router = APIRouter(prefix="/shipments", tags=["shipments"])
FACTORY_ROLES = (UserRole.admin, UserRole.factory_staff)
ALL_ROLES = (UserRole.admin, UserRole.factory_staff, UserRole.buyer)


def serialize_shipment(db: Session, shipment: Shipment) -> ShipmentResponse:
    order = db.get(Order, shipment.order_id)
    links = db.scalars(select(ShipmentPair).where(
        ShipmentPair.shipment_id == shipment.id
    )).all()
    pair_ids = [link.pair_id for link in links]
    pairs = db.scalars(select(PairUnit).where(PairUnit.id.in_(pair_ids))).all() if pair_ids else []
    pair_by_id = {pair.id: pair for pair in pairs}
    events = db.scalars(select(ShipmentTrackingEvent).where(
        ShipmentTrackingEvent.shipment_id == shipment.id
    ).order_by(ShipmentTrackingEvent.occurred_at, ShipmentTrackingEvent.id)).all()
    return ShipmentResponse(
        id=shipment.id,
        shipment_number=shipment.shipment_number,
        order_id=shipment.order_id,
        order_number=order.order_number,
        carrier=shipment.carrier,
        tracking_number=shipment.tracking_number,
        dispatch_reference=shipment.dispatch_reference,
        status=shipment.status,
        notes=shipment.notes,
        dispatched_at=shipment.dispatched_at,
        delivered_at=shipment.delivered_at,
        pairs=[
            ShipmentPairResponse(pair_code=pair_by_id[pid].pair_code, size=pair_by_id[pid].size, status=pair_by_id[pid].status.value)
            for pid in pair_ids if pid in pair_by_id
        ],
        events=[ShipmentTrackingEventResponse.model_validate(event) for event in events],
    )


def shipment_for_user(db: Session, shipment_id: str, user: User) -> Shipment:
    query = select(Shipment).where(Shipment.id == shipment_id)
    if user.role == UserRole.buyer:
        buyer = buyer_for_user(db, user)
        query = query.join(Order, Shipment.order_id == Order.id).where(Order.buyer_id == buyer.id)
    shipment = db.scalar(query)
    if shipment is None:
        raise HTTPException(status_code=404, detail="Shipment not found")
    return shipment


@router.post("/orders/{order_id}", response_model=ShipmentResponse, status_code=status.HTTP_201_CREATED)
def create_shipment(
    order_id: str,
    payload: ShipmentCreate,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles(*FACTORY_ROLES)),
):
    order = db.scalar(select(Order).where(Order.id == order_id).with_for_update())
    if order is None:
        raise HTTPException(status_code=404, detail="Order not found")
    if order.status not in (OrderStatus.in_production, OrderStatus.partially_dispatched):
        raise HTTPException(status_code=409, detail="Only orders in production or partially dispatched can be shipped")
    pair_codes = [code.strip() for code in payload.pair_codes]
    if len(set(pair_codes)) != len(pair_codes) or any(not code for code in pair_codes):
        raise HTTPException(status_code=422, detail="Pair codes must be non-empty and unique")
    pairs = db.scalars(
        select(PairUnit).join(OrderItem).where(
            OrderItem.order_id == order_id,
            PairUnit.pair_code.in_(pair_codes),
        ).order_by(PairUnit.id).with_for_update()
    ).all()
    if len(pairs) != len(pair_codes):
        raise HTTPException(status_code=404, detail="One or more pair codes do not belong to this order")
    if any(pair.status != PairStatus.packed for pair in pairs):
        raise HTTPException(status_code=409, detail="Every pair must pass QC and be packed before shipment")
    existing_ids = set(db.scalars(select(ShipmentPair.pair_id).where(
        ShipmentPair.pair_id.in_([pair.id for pair in pairs])
    )).all())
    if existing_ids:
        raise HTTPException(status_code=409, detail="One or more pairs have already been allocated to a shipment")

    shipment = Shipment(
        shipment_number=f"FFS-{uuid4().hex[:10].upper()}",
        order_id=order.id,
        carrier=payload.carrier.strip(),
        tracking_number=payload.tracking_number.strip() if payload.tracking_number else None,
        dispatch_reference=payload.dispatch_reference,
        status="dispatched",
        notes=payload.notes,
        created_by=user.id,
        dispatched_at=datetime.now(timezone.utc),
    )
    db.add(shipment)
    db.flush()
    db.add_all([
        ShipmentPair(shipment_id=shipment.id, pair_id=pair.id) for pair in pairs
    ])
    db.add_all([
        ProductionEvent(
            pair_id=pair.id, stage="dispatch", event_type="dispatched",
            result=shipment.shipment_number, notes="Allocated to outbound shipment",
            recorded_by=user.id,
        )
        for pair in pairs
    ])
    for pair in pairs:
        pair.status = PairStatus.dispatched
    order.status = OrderStatus.partially_dispatched
    db.add(ShipmentTrackingEvent(
        shipment_id=shipment.id,
        event_code="dispatched",
        description="Shipment created and dispatched from factory",
        location=None,
        occurred_at=shipment.dispatched_at,
        recorded_by=user.id,
    ))
    record_audit(
        db, action="shipment.dispatched", entity_type="shipment",
        entity_id=shipment.id, actor_id=user.id, order_id=order.id,
        after={"shipment_number": shipment.shipment_number, "carrier": shipment.carrier, "tracking_number": shipment.tracking_number, "pair_count": len(pairs), "status": shipment.status},
        request_id=request.headers.get("X-Request-ID"),
    )
    for pair in pairs:
        record_audit(
            db, action="pair.dispatched", entity_type="pair_unit",
            entity_id=pair.id, actor_id=user.id, order_id=order.id, pair_id=pair.id,
            after={"pair_code": pair.pair_code, "shipment_number": shipment.shipment_number, "status": pair.status.value},
            request_id=request.headers.get("X-Request-ID"),
        )
    db.commit()
    db.refresh(shipment)
    return serialize_shipment(db, shipment)


@router.get("", response_model=list[ShipmentResponse])
def list_shipments(
    db: Session = Depends(get_db),
    user: User = Depends(require_roles(*ALL_ROLES)),
):
    query = select(Shipment).order_by(Shipment.dispatched_at.desc()).limit(200)
    if user.role == UserRole.buyer:
        buyer = buyer_for_user(db, user)
        query = query.join(Order, Shipment.order_id == Order.id).where(Order.buyer_id == buyer.id)
    shipments = db.scalars(query).all()
    return [serialize_shipment(db, shipment) for shipment in shipments]


@router.get("/{shipment_id}", response_model=ShipmentResponse)
def get_shipment(
    shipment_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles(*ALL_ROLES)),
):
    shipment = shipment_for_user(db, shipment_id, user)
    return serialize_shipment(db, shipment)


@router.post("/{shipment_id}/events", response_model=ShipmentResponse)
def add_tracking_event(
    shipment_id: str,
    payload: ShipmentEventCreate,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles(*FACTORY_ROLES)),
):
    shipment = db.scalar(select(Shipment).where(Shipment.id == shipment_id).with_for_update())
    if shipment is None:
        raise HTTPException(status_code=404, detail="Shipment not found")
    if shipment.status == "delivered":
        raise HTTPException(status_code=409, detail="Delivered shipments are closed to further tracking updates")

    transitions = {
        "dispatched": {"picked_up", "in_transit", "out_for_delivery", "delivered", "exception"},
        "in_transit": {"in_transit", "out_for_delivery", "delivered", "exception"},
        "out_for_delivery": {"in_transit", "out_for_delivery", "delivered", "exception"},
        "exception": {"in_transit", "out_for_delivery", "delivered", "exception"},
    }
    if payload.event_code not in transitions.get(shipment.status, set()):
        raise HTTPException(status_code=409, detail=f"Tracking event {payload.event_code} is not valid for shipment status {shipment.status}")

    status_by_event = {
        "picked_up": "in_transit",
        "in_transit": "in_transit",
        "out_for_delivery": "out_for_delivery",
        "delivered": "delivered",
        "exception": "exception",
    }
    occurred_at = payload.occurred_at or datetime.now(timezone.utc)
    event = ShipmentTrackingEvent(
        shipment_id=shipment.id,
        event_code=payload.event_code,
        description=payload.description,
        location=payload.location,
        occurred_at=occurred_at,
        recorded_by=user.id,
    )
    previous_status = shipment.status
    db.add(event)
    shipment.status = status_by_event[payload.event_code]
    db.flush()
    record_audit(
        db, action=f"shipment.tracking.{payload.event_code}", entity_type="shipment_tracking_event",
        entity_id=event.id, actor_id=user.id, order_id=shipment.order_id,
        before={"shipment_status": previous_status},
        after={"shipment_status": shipment.status, "event_code": payload.event_code, "description": payload.description, "location": payload.location, "occurred_at": occurred_at},
        request_id=request.headers.get("X-Request-ID"),
    )
    if payload.event_code == "delivered":
        shipment.delivered_at = occurred_at
        order = db.get(Order, shipment.order_id)
        order_pair_ids = select(PairUnit.id).join(OrderItem).where(OrderItem.order_id == order.id)
        shipped_rows = db.execute(
            select(ShipmentPair.pair_id, Shipment.status)
            .join(Shipment, ShipmentPair.shipment_id == Shipment.id)
            .where(ShipmentPair.pair_id.in_(order_pair_ids))
        ).all()
        all_pairs = db.scalar(select(func.count(PairUnit.id)).join(OrderItem).where(OrderItem.order_id == order.id)) or 0
        if len(shipped_rows) == all_pairs and all(row.status == "delivered" for row in shipped_rows):
            order.status = OrderStatus.completed
        else:
            order.status = OrderStatus.partially_dispatched

    db.commit()
    db.refresh(shipment)
    return serialize_shipment(db, shipment)

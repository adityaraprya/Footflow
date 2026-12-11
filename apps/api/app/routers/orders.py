import json
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.db import get_db
from app.audit import record_audit
from app.dependencies import require_roles
from app.models import Buyer, Order, OrderItem, OrderStatus, Product, User, UserRole
from app.schemas import OrderCreate, OrderItemResponse, OrderResponse, OrderReview

router = APIRouter(prefix="/orders", tags=["orders"])

def serialize_order(order: Order) -> OrderResponse:
    return OrderResponse(
        id=order.id,
        order_number=order.order_number,
        buyer_id=order.buyer_id,
        status=order.status.value,
        requested_delivery_date=order.requested_delivery_date,
        committed_delivery_date=order.committed_delivery_date,
        notes=order.notes,
        created_at=order.created_at,
        items=[
            OrderItemResponse(
                id=item.id,
                product_id=item.product_id,
                description=item.description,
                colour=item.colour,
                leather_specification=item.leather_specification,
                sole_specification=item.sole_specification,
                quantity_pairs=item.quantity_pairs,
                size_breakdown=json.loads(item.size_breakdown_json or "{}"),
                customization_notes=item.customization_notes,
            )
            for item in order.items
        ],
    )

def buyer_for_user(db: Session, user: User) -> Buyer:
    buyer = db.scalar(select(Buyer).where(Buyer.user_id == user.id))
    if buyer is None:
        raise HTTPException(status_code=403, detail="Buyer profile is not linked to this account")
    return buyer

@router.post("", response_model=OrderResponse, status_code=status.HTTP_201_CREATED)
def submit_order(
    payload: OrderCreate,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles(UserRole.buyer)),
):
    buyer = buyer_for_user(db, user)
    order_items = []
    for item in payload.items:
        normalized_sizes = {str(size).strip(): quantity for size, quantity in item.size_breakdown.items()}
        if any(not size or quantity <= 0 for size, quantity in normalized_sizes.items()):
            raise HTTPException(status_code=422, detail="Every size must have a positive pair quantity")
        if sum(normalized_sizes.values()) != item.quantity_pairs:
            raise HTTPException(status_code=422, detail="Size breakdown total must equal quantity_pairs")
        if item.product_id:
            product = db.get(Product, item.product_id)
            if product is None or not product.is_active:
                raise HTTPException(status_code=422, detail=f"Product {item.product_id} is unavailable")
        order_items.append(OrderItem(
            product_id=item.product_id,
            description=item.description.strip(),
            colour=item.colour,
            leather_specification=item.leather_specification,
            sole_specification=item.sole_specification,
            quantity_pairs=item.quantity_pairs,
            size_breakdown_json=json.dumps(normalized_sizes),
            customization_notes=item.customization_notes,
        ))

    order = Order(
        order_number=f"FF-{uuid4().hex[:10].upper()}",
        buyer_id=buyer.id,
        status=OrderStatus.submitted,
        requested_delivery_date=payload.requested_delivery_date,
        notes=payload.notes,
        items=order_items,
    )
    db.add(order)
    db.flush()
    record_audit(
        db, action="order.submitted", entity_type="order", entity_id=order.id,
        actor_id=user.id, order_id=order.id,
        after={"order_number": order.order_number, "status": order.status.value, "item_count": len(order_items)},
    )
    db.commit()
    saved = db.scalar(
        select(Order).where(Order.id == order.id).options(selectinload(Order.items))
    )
    return serialize_order(saved)

@router.get("", response_model=list[OrderResponse])
def list_orders(
    db: Session = Depends(get_db),
    user: User = Depends(require_roles(UserRole.admin, UserRole.factory_staff, UserRole.buyer)),
):
    query = select(Order).options(selectinload(Order.items)).order_by(Order.created_at.desc())
    if user.role == UserRole.buyer:
        buyer = buyer_for_user(db, user)
        query = query.where(Order.buyer_id == buyer.id)
    orders = db.scalars(query).all()
    return [serialize_order(order) for order in orders]

@router.get("/{order_id}", response_model=OrderResponse)
def get_order(
    order_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles(UserRole.admin, UserRole.factory_staff, UserRole.buyer)),
):
    query = select(Order).where(Order.id == order_id).options(selectinload(Order.items))
    if user.role == UserRole.buyer:
        buyer = buyer_for_user(db, user)
        query = query.where(Order.buyer_id == buyer.id)
    order = db.scalar(query)
    if order is None:
        # Deliberately return 404 for another buyer's order to avoid confirming its existence.
        raise HTTPException(status_code=404, detail="Order not found")
    return serialize_order(order)

@router.patch("/{order_id}/review", response_model=OrderResponse)
def review_order(
    order_id: str,
    payload: OrderReview,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles(UserRole.admin, UserRole.factory_staff)),
):
    order = db.scalar(select(Order).where(Order.id == order_id).options(selectinload(Order.items)))
    if order is None:
        raise HTTPException(status_code=404, detail="Order not found")
    if order.status not in (OrderStatus.submitted, OrderStatus.under_review):
        raise HTTPException(status_code=409, detail="Only submitted or under-review orders can be reviewed")
    if payload.status == "approved" and payload.committed_delivery_date is None:
        raise HTTPException(status_code=422, detail="A committed delivery date is required for approval")
    if payload.status != "approved" and payload.committed_delivery_date is not None:
        raise HTTPException(status_code=422, detail="Committed delivery date can only be set when approving")
    before = {"status": order.status.value, "committed_delivery_date": order.committed_delivery_date}
    order.status = OrderStatus(payload.status)
    if payload.status == "approved":
        order.committed_delivery_date = payload.committed_delivery_date
    if payload.review_note:
        order.notes = (order.notes or "") + f"\nFactory review: {payload.review_note}"
    record_audit(
        db, action="order.reviewed", entity_type="order", entity_id=order.id,
        actor_id=user.id, order_id=order.id, before=before,
        after={"status": order.status.value, "committed_delivery_date": order.committed_delivery_date, "review_note": payload.review_note},
    )
    db.commit()
    db.refresh(order)
    return serialize_order(order)

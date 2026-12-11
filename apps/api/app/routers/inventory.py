from decimal import Decimal
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.db import get_db
from app.dependencies import require_roles
from app.models import Material, MaterialReservation, Order, OrderItem, OrderStatus, ProductBillOfMaterial, StockMovement, Supplier, User, UserRole
from app.schemas import (
    MaterialCreate, MaterialIssueCreate, MaterialReservationCreate, MaterialResponse,
    ReservationResponse, StockLevelResponse, StockMovementResponse, StockReceiptCreate,
    SupplierCreate, SupplierResponse,
)

router = APIRouter(prefix="/inventory", tags=["inventory"])
FACTORY_ROLES = (UserRole.admin, UserRole.factory_staff)


def _material_or_404(db: Session, material_id: str, lock: bool = False) -> Material:
    query = select(Material).where(Material.id == material_id)
    if lock:
        query = query.with_for_update()
    material = db.scalar(query)
    if material is None or not material.is_active:
        raise HTTPException(status_code=404, detail="Material not found")
    return material


def _stock_values(db: Session, material_id: str) -> tuple[Decimal, Decimal]:
    on_hand = db.scalar(select(func.coalesce(func.sum(StockMovement.quantity_delta), 0)).where(StockMovement.material_id == material_id)) or Decimal("0")
    reserved = db.scalar(
        select(func.coalesce(func.sum(MaterialReservation.quantity - MaterialReservation.issued_quantity), 0))
        .where(MaterialReservation.material_id == material_id, MaterialReservation.status == "active")
    ) or Decimal("0")
    return Decimal(str(on_hand)), Decimal(str(reserved))


@router.get("/materials", response_model=list[MaterialResponse])
def list_materials(db: Session = Depends(get_db), user: User = Depends(require_roles(*FACTORY_ROLES))):
    return db.scalars(select(Material).where(Material.is_active.is_(True)).order_by(Material.name)).all()


@router.post("/materials", response_model=MaterialResponse, status_code=status.HTTP_201_CREATED)
def create_material(payload: MaterialCreate, db: Session = Depends(get_db), user: User = Depends(require_roles(*FACTORY_ROLES))):
    material = Material(**payload.model_dump())
    db.add(material)
    try:
        db.commit()
    except Exception:
        db.rollback()
        raise HTTPException(status_code=409, detail="Material SKU already exists or material could not be created")
    db.refresh(material)
    return material


@router.get("/suppliers", response_model=list[SupplierResponse])
def list_suppliers(db: Session = Depends(get_db), user: User = Depends(require_roles(*FACTORY_ROLES))):
    return db.scalars(select(Supplier).where(Supplier.is_active.is_(True)).order_by(Supplier.name)).all()


@router.post("/suppliers", response_model=SupplierResponse, status_code=status.HTTP_201_CREATED)
def create_supplier(payload: SupplierCreate, db: Session = Depends(get_db), user: User = Depends(require_roles(*FACTORY_ROLES))):
    supplier = Supplier(**payload.model_dump())
    db.add(supplier)
    db.commit()
    db.refresh(supplier)
    return supplier


@router.get("/stock", response_model=list[StockLevelResponse])
def stock_levels(db: Session = Depends(get_db), user: User = Depends(require_roles(*FACTORY_ROLES))):
    materials = db.scalars(select(Material).where(Material.is_active.is_(True)).order_by(Material.name)).all()
    rows = []
    for material in materials:
        on_hand, reserved = _stock_values(db, material.id)
        available = on_hand - reserved
        rows.append(StockLevelResponse(
            material_id=material.id, sku=material.sku, name=material.name,
            category=material.category, unit=material.unit,
            on_hand=float(on_hand), reserved=float(reserved), available=float(available),
            reorder_level=float(material.reorder_level), low_stock=available <= Decimal(str(material.reorder_level)),
        ))
    return rows


def _order_bom_requirements(db: Session, order: Order) -> dict[str, Decimal]:
    requirements: dict[str, Decimal] = {}
    for item in order.items:
        if not item.product_id:
            raise HTTPException(status_code=422, detail=f"Order item {item.id} must be linked to a catalogue product")
        lines = db.scalars(select(ProductBillOfMaterial).where(
            ProductBillOfMaterial.product_id == item.product_id,
            ProductBillOfMaterial.is_active.is_(True),
        )).all()
        if not lines:
            raise HTTPException(status_code=409, detail=f"Product {item.product_id} has no active bill of materials")
        for line in lines:
            raw = Decimal(str(line.quantity_per_pair)) * item.quantity_pairs
            required = raw * (Decimal("1") + Decimal(str(line.wastage_percent)) / Decimal("100"))
            requirements[line.material_id] = requirements.get(line.material_id, Decimal("0")) + required
    return requirements


def _order_reservation_totals(db: Session, order_id: str, material_id: str) -> tuple[Decimal, Decimal]:
    rows = db.scalars(select(MaterialReservation).where(
        MaterialReservation.order_id == order_id,
        MaterialReservation.material_id == material_id,
    )).all()
    issued = sum((Decimal(str(row.issued_quantity)) for row in rows), Decimal("0"))
    active_remaining = sum((
        Decimal(str(row.quantity)) - Decimal(str(row.issued_quantity))
        for row in rows if row.status == "active"
    ), Decimal("0"))
    return issued, active_remaining


@router.get("/orders/{order_id}/material-readiness")
def order_material_readiness(
    order_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles(*FACTORY_ROLES)),
):
    order = db.scalar(select(Order).where(Order.id == order_id).options(selectinload(Order.items)))
    if order is None:
        raise HTTPException(status_code=404, detail="Order not found")
    if order.status not in (OrderStatus.approved, OrderStatus.in_production):
        raise HTTPException(status_code=409, detail="Material readiness is available only for approved or in-production orders")
    requirements = _order_bom_requirements(db, order)
    rows = []
    for material_id, required in requirements.items():
        material = _material_or_404(db, material_id)
        on_hand, total_reserved = _stock_values(db, material_id)
        issued, order_reserved = _order_reservation_totals(db, order.id, material_id)
        available = on_hand - total_reserved
        to_reserve = max(required - issued - order_reserved, Decimal("0"))
        shortage = max(to_reserve - available, Decimal("0"))
        rows.append({
            "material_id": material.id, "sku": material.sku, "name": material.name, "unit": material.unit,
            "required_quantity": float(required), "issued_to_order": float(issued),
            "reserved_for_order": float(order_reserved), "on_hand": float(on_hand),
            "available": float(available), "to_reserve": float(to_reserve),
            "shortage": float(shortage), "low_stock": available <= Decimal(str(material.reorder_level)),
            "ready": shortage == 0,
        })
    return {
        "order_id": order.id, "order_number": order.order_number,
        "ready": all(row["ready"] for row in rows),
        "materials": rows,
    }


@router.post("/orders/{order_id}/reserve-bom")
def reserve_order_bom(
    order_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles(*FACTORY_ROLES)),
):
    order = db.scalar(
        select(Order).where(Order.id == order_id).options(selectinload(Order.items)).with_for_update()
    )
    if order is None:
        raise HTTPException(status_code=404, detail="Order not found")
    if order.status not in (OrderStatus.approved, OrderStatus.in_production):
        raise HTTPException(status_code=409, detail="Materials can only be reserved for approved or in-production orders")
    requirements = _order_bom_requirements(db, order)
    materials = {}
    for material_id in sorted(requirements):
        materials[material_id] = _material_or_404(db, material_id, lock=True)

    pending = []
    shortages = []
    for material_id, required in requirements.items():
        material = materials[material_id]
        on_hand, total_reserved = _stock_values(db, material_id)
        issued, order_reserved = _order_reservation_totals(db, order.id, material_id)
        to_reserve = max(required - issued - order_reserved, Decimal("0"))
        available = on_hand - total_reserved
        if to_reserve > available:
            shortages.append({
                "material_id": material.id, "sku": material.sku, "required_to_reserve": float(to_reserve),
                "available": float(available), "shortage": float(to_reserve - available), "unit": material.unit,
            })
        elif to_reserve > 0:
            pending.append((material, to_reserve))
    if shortages:
        raise HTTPException(status_code=409, detail={
            "message": "Insufficient stock; no BOM reservations were created.",
            "shortages": shortages,
        })

    created = []
    for material, quantity in pending:
        reservation = MaterialReservation(
            material_id=material.id, order_id=order.id, quantity=quantity,
            notes="Automatic reservation from approved order BOM.", created_by=user.id,
        )
        db.add(reservation)
        created.append(reservation)
    db.commit()
    for reservation in created:
        db.refresh(reservation)
    return {
        "order_id": order.id, "order_number": order.order_number,
        "created_count": len(created), "idempotent": len(created) == 0,
        "reservations": [{
            "id": row.id, "material_id": row.material_id,
            "quantity": float(row.quantity), "status": row.status,
        } for row in created],
    }


@router.post("/receipts", response_model=StockMovementResponse, status_code=status.HTTP_201_CREATED)
def receive_stock(payload: StockReceiptCreate, db: Session = Depends(get_db), user: User = Depends(require_roles(*FACTORY_ROLES))):
    material = _material_or_404(db, payload.material_id, lock=True)
    if payload.supplier_id and db.get(Supplier, payload.supplier_id) is None:
        raise HTTPException(status_code=404, detail="Supplier not found")
    movement = StockMovement(
        material_id=material.id, movement_type="receipt", quantity_delta=Decimal(str(payload.quantity)),
        unit_cost=payload.unit_cost, supplier_id=payload.supplier_id, reference=payload.reference,
        notes=payload.notes, created_by=user.id,
    )
    db.add(movement)
    db.commit()
    db.refresh(movement)
    return movement


@router.post("/reservations", response_model=ReservationResponse, status_code=status.HTTP_201_CREATED)
def reserve_material(payload: MaterialReservationCreate, db: Session = Depends(get_db), user: User = Depends(require_roles(*FACTORY_ROLES))):
    material = _material_or_404(db, payload.material_id, lock=True)
    order = db.scalar(select(Order).where(Order.id == payload.order_id).with_for_update())
    if order is None:
        raise HTTPException(status_code=404, detail="Order not found")
    if order.status not in (OrderStatus.approved, OrderStatus.in_production):
        raise HTTPException(status_code=409, detail="Materials can only be reserved for approved or in-production orders")
    on_hand, reserved = _stock_values(db, material.id)
    quantity = Decimal(str(payload.quantity))
    if quantity > on_hand - reserved:
        raise HTTPException(status_code=409, detail="Insufficient available stock")
    reservation = MaterialReservation(
        material_id=material.id, order_id=order.id, quantity=quantity,
        notes=payload.notes, created_by=user.id,
    )
    db.add(reservation)
    db.commit()
    db.refresh(reservation)
    return reservation


@router.post("/reservations/{reservation_id}/release", response_model=ReservationResponse)
def release_reservation(reservation_id: str, db: Session = Depends(get_db), user: User = Depends(require_roles(*FACTORY_ROLES))):
    reservation = db.scalar(select(MaterialReservation).where(MaterialReservation.id == reservation_id).with_for_update())
    if reservation is None:
        raise HTTPException(status_code=404, detail="Reservation not found")
    if reservation.status != "active":
        raise HTTPException(status_code=409, detail="Only active reservations can be released")
    reservation.status = "released"
    db.commit()
    db.refresh(reservation)
    return reservation


@router.post("/issues", response_model=StockMovementResponse, status_code=status.HTTP_201_CREATED)
def issue_reserved_material(payload: MaterialIssueCreate, db: Session = Depends(get_db), user: User = Depends(require_roles(*FACTORY_ROLES))):
    reservation = db.scalar(
        select(MaterialReservation).where(MaterialReservation.id == payload.reservation_id).with_for_update()
    )
    if reservation is None or reservation.status != "active":
        raise HTTPException(status_code=404, detail="Active reservation not found")
    material = _material_or_404(db, reservation.material_id, lock=True)
    quantity = Decimal(str(payload.quantity))
    remaining = Decimal(str(reservation.quantity)) - Decimal(str(reservation.issued_quantity))
    on_hand, _ = _stock_values(db, material.id)
    if quantity > remaining:
        raise HTTPException(status_code=409, detail="Issue quantity exceeds the unissued reservation")
    if quantity > on_hand:
        raise HTTPException(status_code=409, detail="Insufficient physical stock")
    receipt_rows = db.execute(select(StockMovement.quantity_delta, StockMovement.unit_cost).where(
        StockMovement.material_id == material.id,
        StockMovement.movement_type == "receipt",
        StockMovement.quantity_delta > 0,
        StockMovement.unit_cost.is_not(None),
    )).all()
    receipt_quantity = sum((Decimal(str(row[0])) for row in receipt_rows), Decimal("0"))
    receipt_value = sum((Decimal(str(row[0])) * Decimal(str(row[1])) for row in receipt_rows), Decimal("0"))
    moving_average_cost = receipt_value / receipt_quantity if receipt_quantity > 0 else None
    movement = StockMovement(
        material_id=material.id, movement_type="issue", quantity_delta=-quantity,
        unit_cost=moving_average_cost,
        order_id=reservation.order_id, reference=payload.reference, notes=payload.notes, created_by=user.id,
    )
    reservation.issued_quantity = Decimal(str(reservation.issued_quantity)) + quantity
    if reservation.issued_quantity >= reservation.quantity:
        reservation.status = "fulfilled"
    db.add(movement)
    db.commit()
    db.refresh(movement)
    return movement


@router.get("/movements", response_model=list[StockMovementResponse])
def list_movements(material_id: str | None = None, db: Session = Depends(get_db), user: User = Depends(require_roles(*FACTORY_ROLES))):
    query = select(StockMovement).order_by(StockMovement.created_at.desc())
    if material_id:
        query = query.where(StockMovement.material_id == material_id)
    return db.scalars(query.limit(500)).all()


@router.get("/reservations", response_model=list[ReservationResponse])
def list_reservations(order_id: str | None = None, db: Session = Depends(get_db), user: User = Depends(require_roles(*FACTORY_ROLES))):
    query = select(MaterialReservation).order_by(MaterialReservation.created_at.desc())
    if order_id:
        query = query.where(MaterialReservation.order_id == order_id)
    return db.scalars(query.limit(500)).all()

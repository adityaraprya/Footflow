from decimal import Decimal
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.db import get_db
from app.dependencies import require_roles
from app.models import (
    FactoryCostingAssumption, Material, Order, OrderCostEntry, OrderItem,
    OrderStatus, ProductBillOfMaterial, ProductionPlan, StockMovement,
    User, UserRole,
)
from app.schemas import (
    CostingAssumptionResponse, CostingAssumptionUpdate, OrderCostEntryCreate,
    OrderCostEntryResponse, OrderSellingPriceUpdate,
)

router = APIRouter(prefix="/costing", tags=["manufacturing costing"])
FACTORY_ROLES = (UserRole.admin, UserRole.factory_staff)


def _assumptions(db: Session) -> FactoryCostingAssumption:
    item = db.get(FactoryCostingAssumption, 1)
    if item is None:
        item = FactoryCostingAssumption(id=1, currency="INR", labour_rate_per_hour=0, overhead_per_pair=0)
        db.add(item)
        db.flush()
    return item


def _weighted_average_cost(db: Session, material_id: str) -> Decimal | None:
    rows = db.execute(select(StockMovement.quantity_delta, StockMovement.unit_cost).where(
        StockMovement.material_id == material_id,
        StockMovement.movement_type == "receipt",
        StockMovement.quantity_delta > 0,
        StockMovement.unit_cost.is_not(None),
    )).all()
    quantity = sum((Decimal(str(q)) for q, _ in rows), Decimal("0"))
    value = sum((Decimal(str(q)) * Decimal(str(cost)) for q, cost in rows), Decimal("0"))
    return value / quantity if quantity > 0 else None


def _order_report(db: Session, order: Order) -> dict:
    assumptions = _assumptions(db)
    items = db.scalars(select(OrderItem).where(OrderItem.order_id == order.id).order_by(OrderItem.id)).all()
    total_pairs = sum(item.quantity_pairs for item in items) or 1
    material_movements = db.scalars(select(StockMovement).where(
        StockMovement.order_id == order.id,
        StockMovement.movement_type == "issue",
    )).all()
    priced_actual_material = sum(
        (abs(Decimal(str(m.quantity_delta))) * Decimal(str(m.unit_cost))
         for m in material_movements if m.unit_cost is not None),
        Decimal("0"),
    )
    unpriced_qty = sum(
        (abs(Decimal(str(m.quantity_delta))) for m in material_movements if m.unit_cost is None),
        Decimal("0"),
    )
    issued_by_material = {}
    for movement in material_movements:
        issued_by_material[movement.material_id] = issued_by_material.get(movement.material_id, Decimal("0")) + abs(Decimal(str(movement.quantity_delta)))
    expected_by_material = {}
    for order_item in items:
        if not order_item.product_id:
            continue
        bom_rows = db.scalars(select(ProductBillOfMaterial).where(
            ProductBillOfMaterial.product_id == order_item.product_id,
            ProductBillOfMaterial.is_active.is_(True),
        )).all()
        for bom_row in bom_rows:
            expected = Decimal(str(bom_row.quantity_per_pair)) * order_item.quantity_pairs
            expected *= Decimal("1") + Decimal(str(bom_row.wastage_percent)) / Decimal("100")
            expected_by_material[bom_row.material_id] = expected_by_material.get(bom_row.material_id, Decimal("0")) + expected
    unissued_required_qty = sum(
        (max(expected - issued_by_material.get(material_id, Decimal("0")), Decimal("0"))
         for material_id, expected in expected_by_material.items()),
        Decimal("0"),
    )
    cost_entries = db.scalars(select(OrderCostEntry).where(OrderCostEntry.order_id == order.id)).all()
    order_level_entries = [entry for entry in cost_entries if entry.order_item_id is None]
    reports = []
    total_revenue = Decimal("0")
    total_estimated = Decimal("0")
    total_actual_known = Decimal("0")
    for item in items:
        share = Decimal(item.quantity_pairs) / Decimal(total_pairs)
        estimated_material = Decimal("0")
        if item.product_id:
            bom = db.scalars(select(ProductBillOfMaterial).where(
                ProductBillOfMaterial.product_id == item.product_id,
                ProductBillOfMaterial.is_active.is_(True),
            )).all()
            for line in bom:
                unit_cost = _weighted_average_cost(db, line.material_id)
                if unit_cost is not None:
                    quantity = Decimal(str(line.quantity_per_pair)) * Decimal(item.quantity_pairs)
                    quantity *= Decimal("1") + Decimal(str(line.wastage_percent)) / Decimal("100")
                    estimated_material += quantity * unit_cost
        plan = db.scalar(select(ProductionPlan).where(ProductionPlan.order_item_id == item.id))
        estimated_labor_minutes = Decimal(str(plan.estimated_labor_minutes)) if plan else Decimal("0")
        estimated_labor = estimated_labor_minutes / Decimal("60") * Decimal(str(assumptions.labour_rate_per_hour))
        estimated_overhead = Decimal(item.quantity_pairs) * Decimal(str(assumptions.overhead_per_pair))
        estimated_total = estimated_material + estimated_labor + estimated_overhead

        item_entries = [entry for entry in cost_entries if entry.order_item_id == item.id]
        direct_labor = sum((Decimal(str(e.amount)) for e in item_entries if e.cost_type == "direct_labor"), Decimal("0"))
        overhead = sum((Decimal(str(e.amount)) for e in item_entries if e.cost_type == "overhead"), Decimal("0"))
        other = sum((Decimal(str(e.amount)) for e in item_entries if e.cost_type == "other"), Decimal("0"))
        direct_labor += sum((Decimal(str(e.amount)) * share for e in order_level_entries if e.cost_type == "direct_labor"), Decimal("0"))
        overhead += sum((Decimal(str(e.amount)) * share for e in order_level_entries if e.cost_type == "overhead"), Decimal("0"))
        other += sum((Decimal(str(e.amount)) * share for e in order_level_entries if e.cost_type == "other"), Decimal("0"))
        actual_material = priced_actual_material * share
        actual_total = actual_material + direct_labor + overhead + other
        revenue = Decimal(str(item.selling_price_per_pair or 0)) * item.quantity_pairs
        total_revenue += revenue
        total_estimated += estimated_total
        total_actual_known += actual_total
        reports.append({
            "order_item_id": item.id, "description": item.description,
            "quantity_pairs": item.quantity_pairs,
            "selling_price_per_pair": float(item.selling_price_per_pair) if item.selling_price_per_pair is not None else None,
            "revenue": float(revenue),
            "estimated_material_cost": float(estimated_material),
            "estimated_labor_cost": float(estimated_labor),
            "estimated_overhead": float(estimated_overhead),
            "estimated_total_cost": float(estimated_total),
            "estimated_cost_per_pair": float(estimated_total / item.quantity_pairs) if item.quantity_pairs else 0,
            "actual_material_cost": float(actual_material),
            "actual_labor_cost": float(direct_labor),
            "actual_overhead": float(overhead),
            "actual_other_cost": float(other),
            "actual_known_cost": float(actual_total),
            "actual_known_cost_per_pair": float(actual_total / item.quantity_pairs) if item.quantity_pairs else 0,
            "gross_profit_on_known_cost": float(revenue - actual_total) if item.selling_price_per_pair is not None else None,
        })
    missing_price_items = sum(1 for item in items if item.selling_price_per_pair is None)
    return {
        "order_id": order.id, "order_number": order.order_number,
        "status": order.status.value if hasattr(order.status, "value") else str(order.status),
        "currency": assumptions.currency,
        "items": reports,
        "total_pairs": sum(item.quantity_pairs for item in items),
        "revenue": float(total_revenue) if not missing_price_items else None,
        "estimated_total_cost": float(total_estimated),
        "actual_known_cost": float(total_actual_known),
        "material_cost_complete": unpriced_qty == 0 and unissued_required_qty == 0,
        "unpriced_material_issue_quantity": float(unpriced_qty),
        "unissued_required_material_quantity": float(unissued_required_qty),
        "gross_profit_on_known_cost": float(total_revenue - total_actual_known) if not missing_price_items else None,
        "gross_margin_percent_on_known_cost": float((total_revenue - total_actual_known) / total_revenue * 100) if total_revenue > 0 and not missing_price_items else None,
        "missing_selling_price_items": missing_price_items,
        "cost_entries": [OrderCostEntryResponse.model_validate(entry).model_dump(mode="json") for entry in cost_entries],
    }


@router.get("/assumptions", response_model=CostingAssumptionResponse)
def get_assumptions(db: Session = Depends(get_db), user: User = Depends(require_roles(*FACTORY_ROLES))):
    item = _assumptions(db)
    db.commit()
    db.refresh(item)
    return item


@router.put("/assumptions", response_model=CostingAssumptionResponse)
def update_assumptions(payload: CostingAssumptionUpdate, db: Session = Depends(get_db), user: User = Depends(require_roles(UserRole.admin))):
    item = _assumptions(db)
    item.currency = payload.currency
    item.labour_rate_per_hour = Decimal(str(payload.labour_rate_per_hour))
    item.overhead_per_pair = Decimal(str(payload.overhead_per_pair))
    item.updated_by = user.id
    db.commit()
    db.refresh(item)
    return item


@router.patch("/orders/{order_id}/items/{item_id}/selling-price")
def set_selling_price(order_id: str, item_id: str, payload: OrderSellingPriceUpdate, db: Session = Depends(get_db), user: User = Depends(require_roles(UserRole.admin))):
    order = db.get(Order, order_id)
    item = db.scalar(select(OrderItem).where(OrderItem.id == item_id, OrderItem.order_id == order_id))
    if order is None or item is None:
        raise HTTPException(status_code=404, detail="Order item not found")
    item.selling_price_per_pair = Decimal(str(payload.selling_price_per_pair))
    db.commit()
    return {"order_id": order_id, "order_item_id": item_id, "selling_price_per_pair": float(item.selling_price_per_pair)}


@router.post("/orders/{order_id}/entries", response_model=OrderCostEntryResponse, status_code=status.HTTP_201_CREATED)
def add_cost_entry(order_id: str, payload: OrderCostEntryCreate, db: Session = Depends(get_db), user: User = Depends(require_roles(*FACTORY_ROLES))):
    order = db.get(Order, order_id)
    if order is None:
        raise HTTPException(status_code=404, detail="Order not found")
    if payload.order_item_id and db.scalar(select(OrderItem.id).where(
        OrderItem.id == payload.order_item_id, OrderItem.order_id == order_id
    )) is None:
        raise HTTPException(status_code=404, detail="Order item not found in this order")
    if payload.cost_type == "direct_labor":
        if payload.labour_minutes is None:
            raise HTTPException(status_code=422, detail="Direct labour entries require labour_minutes")
        rate = payload.hourly_rate
        if rate is None:
            rate = float(_assumptions(db).labour_rate_per_hour)
        amount = Decimal(str(payload.labour_minutes)) / Decimal("60") * Decimal(str(rate))
        minutes = Decimal(str(payload.labour_minutes))
        hourly_rate = Decimal(str(rate))
    else:
        if payload.amount is None:
            raise HTTPException(status_code=422, detail="Overhead and other entries require an amount")
        amount = Decimal(str(payload.amount))
        minutes = None
        hourly_rate = None
    entry = OrderCostEntry(
        order_id=order_id, order_item_id=payload.order_item_id,
        cost_type=payload.cost_type, description=payload.description.strip(),
        labour_minutes=minutes, hourly_rate=hourly_rate, amount=amount,
        recorded_by=user.id,
    )
    db.add(entry)
    db.commit()
    db.refresh(entry)
    return entry


@router.get("/orders/{order_id}/report")
def get_order_cost_report(order_id: str, db: Session = Depends(get_db), user: User = Depends(require_roles(*FACTORY_ROLES))):
    order = db.scalar(select(Order).where(Order.id == order_id).options(selectinload(Order.items)))
    if order is None:
        raise HTTPException(status_code=404, detail="Order not found")
    return _order_report(db, order)


@router.get("/profitability")
def profitability(db: Session = Depends(get_db), user: User = Depends(require_roles(*FACTORY_ROLES))):
    orders = db.scalars(select(Order).order_by(Order.created_at.desc()).limit(200)).all()
    reports = [_order_report(db, order) for order in orders]
    return [{
        "order_id": report["order_id"], "order_number": report["order_number"],
        "status": report["status"], "currency": report["currency"],
        "pairs": report["total_pairs"], "revenue": report["revenue"],
        "estimated_cost": report["estimated_total_cost"],
        "actual_known_cost": report["actual_known_cost"],
        "material_cost_complete": report["material_cost_complete"],
        "gross_profit": report["gross_profit_on_known_cost"],
        "gross_margin_percent": report["gross_margin_percent_on_known_cost"],
    } for report in reports]

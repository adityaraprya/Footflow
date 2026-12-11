from datetime import datetime
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.db import get_db
from app.dependencies import require_roles
from app.models import (
    Material, Order, OrderItem, OrderStatus, Product, ProductBillOfMaterial,
    ProductRouteStage, ProductionPlan, User, UserRole,
)
from app.schemas import (
    BomCreate, BomResponse, ProductionPlanCreate, ProductionPlanResponse,
    ProductRoutingResponse, RouteStageCreate, RouteStageResponse,
)

router = APIRouter(prefix="/planning", tags=["production planning"])
FACTORY_ROLES = (UserRole.admin, UserRole.factory_staff)


def _product_or_404(db: Session, product_id: str) -> Product:
    product = db.get(Product, product_id)
    if product is None or not product.is_active:
        raise HTTPException(status_code=404, detail="Active product not found")
    return product


@router.get("/products/{product_id}/configuration", response_model=ProductRoutingResponse)
def get_product_configuration(
    product_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles(*FACTORY_ROLES)),
):
    _product_or_404(db, product_id)
    stages = db.scalars(
        select(ProductRouteStage)
        .where(ProductRouteStage.product_id == product_id, ProductRouteStage.is_active.is_(True))
        .order_by(ProductRouteStage.sequence)
    ).all()
    bom = db.scalars(
        select(ProductBillOfMaterial)
        .where(ProductBillOfMaterial.product_id == product_id, ProductBillOfMaterial.is_active.is_(True))
        .order_by(ProductBillOfMaterial.created_at)
    ).all()
    return {"product_id": product_id, "routing": stages, "bill_of_materials": bom}


@router.post("/products/{product_id}/routing/stages", response_model=RouteStageResponse, status_code=status.HTTP_201_CREATED)
def add_route_stage(
    product_id: str,
    payload: RouteStageCreate,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles(*FACTORY_ROLES)),
):
    _product_or_404(db, product_id)
    duplicate = db.scalar(select(ProductRouteStage).where(
        ProductRouteStage.product_id == product_id,
        ProductRouteStage.sequence == payload.sequence,
        ProductRouteStage.is_active.is_(True),
    ))
    if duplicate:
        raise HTTPException(status_code=409, detail="An active stage already uses this sequence number")
    stage = ProductRouteStage(
        product_id=product_id, stage_code=payload.stage_code.strip().lower().replace(" ", "_"),
        stage_name=payload.stage_name.strip(), sequence=payload.sequence,
        estimated_minutes_per_pair=payload.estimated_minutes_per_pair,
    )
    db.add(stage)
    db.commit()
    db.refresh(stage)
    return stage


@router.post("/products/{product_id}/bom", response_model=BomResponse, status_code=status.HTTP_201_CREATED)
def add_bom_line(
    product_id: str,
    payload: BomCreate,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles(*FACTORY_ROLES)),
):
    _product_or_404(db, product_id)
    material = db.get(Material, payload.material_id)
    if material is None or not material.is_active:
        raise HTTPException(status_code=404, detail="Active material not found")
    duplicate = db.scalar(select(ProductBillOfMaterial).where(
        ProductBillOfMaterial.product_id == product_id,
        ProductBillOfMaterial.material_id == payload.material_id,
        ProductBillOfMaterial.is_active.is_(True),
    ))
    if duplicate:
        raise HTTPException(status_code=409, detail="This material already has an active BOM line")
    line = ProductBillOfMaterial(
        product_id=product_id, material_id=material.id,
        quantity_per_pair=Decimal(str(payload.quantity_per_pair)),
        wastage_percent=Decimal(str(payload.wastage_percent)),
    )
    db.add(line)
    db.commit()
    db.refresh(line)
    return line


def _order_or_404(db: Session, order_id: str) -> Order:
    order = db.scalar(
        select(Order).where(Order.id == order_id).options(selectinload(Order.items))
    )
    if order is None:
        raise HTTPException(status_code=404, detail="Order not found")
    return order


@router.get("/orders/{order_id}/requirements")
def get_order_requirements(
    order_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles(*FACTORY_ROLES)),
):
    order = _order_or_404(db, order_id)
    if order.status not in (OrderStatus.approved, OrderStatus.in_production):
        raise HTTPException(status_code=409, detail="Planning is available only for approved or in-production orders")
    requirements = {}
    item_summaries = []
    for item in order.items:
        if not item.product_id:
            raise HTTPException(status_code=422, detail=f"Order item {item.id} must be linked to a catalogue product before planning")
        stages = db.scalars(select(ProductRouteStage).where(
            ProductRouteStage.product_id == item.product_id,
            ProductRouteStage.is_active.is_(True),
        )).all()
        bom_lines = db.scalars(select(ProductBillOfMaterial).where(
            ProductBillOfMaterial.product_id == item.product_id,
            ProductBillOfMaterial.is_active.is_(True),
        )).all()
        if not stages:
            raise HTTPException(status_code=409, detail=f"Product {item.product_id} has no active production routing")
        if not bom_lines:
            raise HTTPException(status_code=409, detail=f"Product {item.product_id} has no active bill of materials")
        labor_minutes = sum(Decimal(str(s.estimated_minutes_per_pair)) for s in stages) * item.quantity_pairs
        item_summaries.append({
            "order_item_id": item.id,
            "product_id": item.product_id,
            "quantity_pairs": item.quantity_pairs,
            "estimated_labor_minutes": float(labor_minutes),
            "routing": [{"stage_code": s.stage_code, "stage_name": s.stage_name, "sequence": s.sequence,
                         "estimated_minutes_per_pair": float(s.estimated_minutes_per_pair)} for s in sorted(stages, key=lambda x: x.sequence)],
        })
        for line in bom_lines:
            material = db.get(Material, line.material_id)
            raw = Decimal(str(line.quantity_per_pair)) * item.quantity_pairs
            total = raw * (Decimal("1") + Decimal(str(line.wastage_percent)) / Decimal("100"))
            key = line.material_id
            if key not in requirements:
                requirements[key] = {
                    "material_id": line.material_id,
                    "sku": material.sku,
                    "material_name": material.name,
                    "unit": material.unit,
                    "required_quantity": Decimal("0"),
                }
            requirements[key]["required_quantity"] += total
    return {
        "order_id": order.id,
        "order_number": order.order_number,
        "committed_delivery_date": order.committed_delivery_date,
        "items": item_summaries,
        "materials": [{**v, "required_quantity": float(v["required_quantity"])} for v in requirements.values()],
    }


@router.post("/orders/{order_id}/plans", response_model=list[ProductionPlanResponse], status_code=status.HTTP_201_CREATED)
def create_order_plans(
    order_id: str,
    payload: ProductionPlanCreate,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles(*FACTORY_ROLES)),
):
    order = _order_or_404(db, order_id)
    if order.status not in (OrderStatus.approved, OrderStatus.in_production):
        raise HTTPException(status_code=409, detail="Only approved or in-production orders can be planned")
    if payload.planned_end_at <= payload.planned_start_at:
        raise HTTPException(status_code=422, detail="Planned end must be after planned start")
    plans = []
    for item in order.items:
        if not item.product_id:
            raise HTTPException(status_code=422, detail=f"Order item {item.id} has no catalogue product")
        route = db.scalars(select(ProductRouteStage).where(
            ProductRouteStage.product_id == item.product_id,
            ProductRouteStage.is_active.is_(True),
        )).all()
        bom = db.scalars(select(ProductBillOfMaterial).where(
            ProductBillOfMaterial.product_id == item.product_id,
            ProductBillOfMaterial.is_active.is_(True),
        )).all()
        if not route or not bom:
            raise HTTPException(status_code=409, detail=f"Product {item.product_id} requires routing and BOM configuration")
        existing = db.scalar(select(ProductionPlan).where(ProductionPlan.order_item_id == item.id))
        if existing:
            raise HTTPException(status_code=409, detail=f"Order item {item.id} already has a production plan")
        labor = sum(Decimal(str(s.estimated_minutes_per_pair)) for s in route) * item.quantity_pairs
        plans.append(ProductionPlan(
            order_item_id=item.id,
            planned_start_at=payload.planned_start_at,
            planned_end_at=payload.planned_end_at,
            estimated_labor_minutes=labor,
            status="planned",
            notes=payload.notes,
            created_by=user.id,
        ))
    db.add_all(plans)
    db.commit()
    for plan in plans:
        db.refresh(plan)
    return plans


@router.get("/orders/{order_id}/plans", response_model=list[ProductionPlanResponse])
def list_order_plans(
    order_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles(*FACTORY_ROLES)),
):
    _order_or_404(db, order_id)
    return db.scalars(
        select(ProductionPlan).join(OrderItem).where(OrderItem.order_id == order_id)
    ).all()

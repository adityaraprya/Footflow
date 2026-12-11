from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.db import get_db
from app.audit import record_audit
from app.dependencies import require_roles
from app.models import (
    Order, OrderItem, PairDefect, PairStatus, PairUnit, Product,
    ProductionEvent, QualityChecklistItem, QualityInspection,
    QualityInspectionResult, User, UserRole,
)
from app.schemas import (
    DefectResolve, InspectionDefectCreate, InspectionResultResponse,
    PairDefectResponse, QualityChecklistItemCreate,
    QualityChecklistItemResponse, QualityInspectionCreate,
    QualityInspectionResponse, QualityMetricsResponse,
)

router = APIRouter(prefix="/quality", tags=["quality"])
FACTORY_ROLES = (UserRole.admin, UserRole.factory_staff)


def _pair_context(db: Session, pair_code: str):
    pair = db.scalar(
        select(PairUnit).where(PairUnit.pair_code == pair_code)
        .options(selectinload(PairUnit.order_item))
    )
    if pair is None:
        raise HTTPException(status_code=404, detail="Pair not found")
    if pair.order_item.product_id is None:
        raise HTTPException(status_code=409, detail="Pair order item must reference a catalogue product for quality checklist configuration")
    return pair


@router.get("/products/{product_id}/checklist", response_model=list[QualityChecklistItemResponse])
def get_checklist(product_id: str, db: Session = Depends(get_db), user: User = Depends(require_roles(*FACTORY_ROLES))):
    if db.get(Product, product_id) is None:
        raise HTTPException(status_code=404, detail="Product not found")
    return db.scalars(select(QualityChecklistItem).where(
        QualityChecklistItem.product_id == product_id,
        QualityChecklistItem.is_active.is_(True),
    ).order_by(QualityChecklistItem.created_at)).all()


@router.post("/products/{product_id}/checklist", response_model=QualityChecklistItemResponse, status_code=status.HTTP_201_CREATED)
def add_checklist_item(product_id: str, payload: QualityChecklistItemCreate, db: Session = Depends(get_db), user: User = Depends(require_roles(*FACTORY_ROLES))):
    if db.get(Product, product_id) is None:
        raise HTTPException(status_code=404, detail="Product not found")
    exists = db.scalar(select(QualityChecklistItem.id).where(
        QualityChecklistItem.product_id == product_id,
        QualityChecklistItem.code == payload.code,
    ))
    if exists:
        raise HTTPException(status_code=409, detail="Checklist code already exists for this product")
    item = QualityChecklistItem(product_id=product_id, **payload.model_dump())
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


@router.post("/pairs/{pair_code}/inspections", response_model=QualityInspectionResponse, status_code=status.HTTP_201_CREATED)
def create_inspection(pair_code: str, payload: QualityInspectionCreate, request: Request, db: Session = Depends(get_db), user: User = Depends(require_roles(*FACTORY_ROLES))):
    pair = _pair_context(db, pair_code)
    if pair.status not in (PairStatus.in_production, PairStatus.quality_hold):
        raise HTTPException(status_code=409, detail="Only in-production or quality-hold pairs can be inspected")
    checklist = db.scalars(select(QualityChecklistItem).where(
        QualityChecklistItem.product_id == pair.order_item.product_id,
        QualityChecklistItem.is_active.is_(True),
    )).all()
    submitted_ids = [item.checklist_item_id for item in payload.results]
    if len(set(submitted_ids)) != len(submitted_ids):
        raise HTTPException(status_code=422, detail="Duplicate checklist results are not allowed")
    valid_ids = {item.id for item in checklist}
    if any(item_id not in valid_ids for item_id in submitted_ids):
        raise HTTPException(status_code=422, detail="Checklist result does not belong to this product")
    required_ids = {item.id for item in checklist if item.is_required}
    if not required_ids.issubset(set(submitted_ids)):
        raise HTTPException(status_code=422, detail="All required checklist items must have a result")
    failed_checks = any(item.result == "fail" for item in payload.results)
    if payload.outcome == "pass" and (failed_checks or payload.defects):
        raise HTTPException(status_code=422, detail="A passing inspection cannot contain failed checks or defects")
    if payload.outcome in ("fail", "hold") and not payload.defects and not failed_checks:
        raise HTTPException(status_code=422, detail="A failed or held inspection must record a failed check or defect")
    inspection = QualityInspection(
        pair_id=pair.id, inspector_id=user.id, outcome=payload.outcome, notes=payload.notes,
        inspected_at=datetime.now(timezone.utc),
    )
    db.add(inspection)
    db.flush()
    results = [
        QualityInspectionResult(inspection_id=inspection.id, **item.model_dump())
        for item in payload.results
    ]
    defects = [
        PairDefect(pair_id=pair.id, inspection_id=inspection.id, **item.model_dump())
        for item in payload.defects
    ]
    db.add_all(results + defects)
    db.flush()
    event_type = "quality_pass" if payload.outcome == "pass" else "quality_hold"
    if event_type == "quality_pass":
        pair.status = PairStatus.passed
    else:
        pair.status = PairStatus.quality_hold
    db.add(ProductionEvent(
        pair_id=pair.id, stage="quality_control", event_type=event_type,
        result=payload.outcome, notes=payload.notes, recorded_by=user.id,
    ))
    order = db.get(Order, pair.order_item.order_id)
    record_audit(
        db, action="quality.inspection.created", entity_type="quality_inspection",
        entity_id=inspection.id, actor_id=user.id, order_id=order.id, pair_id=pair.id,
        after={"outcome": payload.outcome, "notes": payload.notes, "check_count": len(results), "defect_count": len(defects)},
        request_id=request.headers.get("X-Request-ID"),
    )
    for defect in defects:
        record_audit(
            db, action="quality.defect.created", entity_type="pair_defect",
            entity_id=defect.id, actor_id=user.id, order_id=order.id, pair_id=pair.id,
            after={"defect_code": defect.defect_code, "category": defect.category, "severity": defect.severity, "status": defect.status},
            request_id=request.headers.get("X-Request-ID"),
        )
    db.commit()
    db.refresh(inspection)
    return QualityInspectionResponse(
        id=inspection.id, pair_id=pair.id, outcome=inspection.outcome,
        notes=inspection.notes, inspected_at=inspection.inspected_at,
        results=[InspectionResultResponse.model_validate(row) for row in results],
        defects=[PairDefectResponse.model_validate(row) for row in defects],
    )


@router.get("/pairs/{pair_code}/history", response_model=list[QualityInspectionResponse])
def inspection_history(pair_code: str, db: Session = Depends(get_db), user: User = Depends(require_roles(*FACTORY_ROLES))):
    pair = _pair_context(db, pair_code)
    inspections = db.scalars(
        select(QualityInspection).where(QualityInspection.pair_id == pair.id)
        .order_by(QualityInspection.inspected_at.desc())
    ).all()
    output = []
    for inspection in inspections:
        results = db.scalars(select(QualityInspectionResult).where(QualityInspectionResult.inspection_id == inspection.id)).all()
        defects = db.scalars(select(PairDefect).where(PairDefect.inspection_id == inspection.id)).all()
        output.append(QualityInspectionResponse(
            id=inspection.id, pair_id=pair.id, outcome=inspection.outcome,
            notes=inspection.notes, inspected_at=inspection.inspected_at,
            results=[InspectionResultResponse.model_validate(row) for row in results],
            defects=[PairDefectResponse.model_validate(row) for row in defects],
        ))
    return output


@router.post("/defects/{defect_id}/resolve", response_model=PairDefectResponse)
def resolve_defect(defect_id: str, payload: DefectResolve, request: Request, db: Session = Depends(get_db), user: User = Depends(require_roles(*FACTORY_ROLES))):
    defect = db.get(PairDefect, defect_id)
    if defect is None:
        raise HTTPException(status_code=404, detail="Defect not found")
    if defect.status != "open":
        raise HTTPException(status_code=409, detail="Defect is already resolved")
    before = {"status": defect.status, "resolution_notes": defect.resolution_notes, "resolved_by": defect.resolved_by, "resolved_at": defect.resolved_at}
    defect.status = "resolved"
    defect.resolution_notes = payload.resolution_notes
    defect.resolved_by = user.id
    defect.resolved_at = datetime.now(timezone.utc)
    pair = db.get(PairUnit, defect.pair_id)
    order = db.get(Order, pair.order_item.order_id)
    record_audit(
        db, action="quality.defect.resolved", entity_type="pair_defect",
        entity_id=defect.id, actor_id=user.id, order_id=order.id, pair_id=pair.id,
        before=before,
        after={"status": defect.status, "resolution_notes": defect.resolution_notes, "resolved_by": user.id, "resolved_at": defect.resolved_at},
        request_id=request.headers.get("X-Request-ID"),
    )
    db.commit()
    db.refresh(defect)
    return defect


@router.get("/metrics", response_model=QualityMetricsResponse)
def quality_metrics(db: Session = Depends(get_db), user: User = Depends(require_roles(*FACTORY_ROLES))):
    total = db.scalar(select(func.count(QualityInspection.id))) or 0
    inspected = db.scalar(select(func.count(func.distinct(QualityInspection.pair_id)))) or 0
    defects = db.scalar(select(func.count(PairDefect.id))) or 0
    open_defects = db.scalar(select(func.count(PairDefect.id)).where(PairDefect.status == "open")) or 0
    ordered = db.scalars(select(QualityInspection).order_by(QualityInspection.pair_id, QualityInspection.inspected_at, QualityInspection.id)).all()
    first_outcome = {}
    for inspection in ordered:
        first_outcome.setdefault(inspection.pair_id, inspection.outcome)
    first_passes = sum(1 for value in first_outcome.values() if value == "pass")
    yield_percent = round((first_passes / inspected) * 100, 2) if inspected else 0.0
    return QualityMetricsResponse(
        total_inspections=total, inspected_pairs=inspected, defect_count=defects,
        open_defects=open_defects, first_pass_yield_percent=yield_percent,
    )

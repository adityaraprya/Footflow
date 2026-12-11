from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db import get_db
from app.dependencies import require_roles
from app.models import (
    FactoryOperator, FactoryShift, OrderItem, ProductRouteStage, ProductionPlan,
    User, UserRole, Workstation, WorkstationSchedule,
)
from app.schemas import (
    OperatorCreate, OperatorResponse, ScheduleCreate, ScheduleResponse,
    ShiftCreate, ShiftResponse, WorkstationCreate, WorkstationResponse,
)

router = APIRouter(prefix="/scheduling", tags=["factory scheduling"])
FACTORY_ROLES = (UserRole.admin, UserRole.factory_staff)


@router.get("/timezone")
def get_factory_timezone(user: User = Depends(require_roles(*FACTORY_ROLES))):
    return {"timezone": settings.factory_timezone}


@router.get("/workstations", response_model=list[WorkstationResponse])
def list_workstations(db: Session = Depends(get_db), user: User = Depends(require_roles(*FACTORY_ROLES))):
    return db.scalars(select(Workstation).where(Workstation.is_active.is_(True)).order_by(Workstation.department, Workstation.code)).all()


@router.post("/workstations", response_model=WorkstationResponse, status_code=status.HTTP_201_CREATED)
def create_workstation(payload: WorkstationCreate, db: Session = Depends(get_db), user: User = Depends(require_roles(*FACTORY_ROLES))):
    code = payload.code.strip().upper()
    if db.scalar(select(Workstation).where(func.lower(Workstation.code) == code.lower())):
        raise HTTPException(status_code=409, detail="Workstation code already exists")
    item = Workstation(code=code, name=payload.name.strip(), department=payload.department.strip(), parallel_capacity=payload.parallel_capacity)
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


@router.get("/operators", response_model=list[OperatorResponse])
def list_operators(db: Session = Depends(get_db), user: User = Depends(require_roles(*FACTORY_ROLES))):
    return db.scalars(select(FactoryOperator).where(FactoryOperator.is_active.is_(True)).order_by(FactoryOperator.full_name)).all()


@router.post("/operators", response_model=OperatorResponse, status_code=status.HTTP_201_CREATED)
def create_operator(payload: OperatorCreate, db: Session = Depends(get_db), user: User = Depends(require_roles(*FACTORY_ROLES))):
    code = payload.employee_code.strip().upper()
    if db.scalar(select(FactoryOperator).where(func.lower(FactoryOperator.employee_code) == code.lower())):
        raise HTTPException(status_code=409, detail="Employee code already exists")
    item = FactoryOperator(employee_code=code, full_name=payload.full_name.strip(), skill_department=payload.skill_department.strip())
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


@router.get("/shifts", response_model=list[ShiftResponse])
def list_shifts(db: Session = Depends(get_db), user: User = Depends(require_roles(*FACTORY_ROLES))):
    return db.scalars(select(FactoryShift).where(FactoryShift.is_active.is_(True)).order_by(FactoryShift.weekday, FactoryShift.start_time)).all()


@router.post("/shifts", response_model=ShiftResponse, status_code=status.HTTP_201_CREATED)
def create_shift(payload: ShiftCreate, db: Session = Depends(get_db), user: User = Depends(require_roles(*FACTORY_ROLES))):
    if payload.end_time <= payload.start_time:
        raise HTTPException(status_code=422, detail="Shift end must be later than shift start; overnight shifts are not supported yet")
    duplicate = db.scalar(select(FactoryShift).where(
        FactoryShift.weekday == payload.weekday, FactoryShift.name == payload.name.strip(), FactoryShift.is_active.is_(True)
    ))
    if duplicate:
        raise HTTPException(status_code=409, detail="A shift with this name already exists on that weekday")
    item = FactoryShift(name=payload.name.strip(), weekday=payload.weekday, start_time=payload.start_time, end_time=payload.end_time)
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


@router.get("/schedule", response_model=list[ScheduleResponse])
def list_schedule(
    starts_from: datetime | None = None,
    ends_before: datetime | None = None,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles(*FACTORY_ROLES)),
):
    query = select(WorkstationSchedule).order_by(WorkstationSchedule.starts_at)
    if starts_from:
        query = query.where(WorkstationSchedule.ends_at > starts_from)
    if ends_before:
        query = query.where(WorkstationSchedule.starts_at < ends_before)
    return db.scalars(query).all()


@router.post("/schedule", response_model=ScheduleResponse, status_code=status.HTTP_201_CREATED)
def create_schedule(payload: ScheduleCreate, db: Session = Depends(get_db), user: User = Depends(require_roles(*FACTORY_ROLES))):
    factory_tz = ZoneInfo(settings.factory_timezone)
    local_start = payload.starts_at.astimezone(factory_tz) if payload.starts_at.tzinfo else payload.starts_at.replace(tzinfo=factory_tz)
    local_end = payload.ends_at.astimezone(factory_tz) if payload.ends_at.tzinfo else payload.ends_at.replace(tzinfo=factory_tz)
    schedule_start_utc = local_start.astimezone(timezone.utc)
    schedule_end_utc = local_end.astimezone(timezone.utc)
    if schedule_end_utc <= schedule_start_utc:
        raise HTTPException(status_code=422, detail="Schedule end must be after start")
    if local_start.date() != local_end.date():
        raise HTTPException(status_code=422, detail="A schedule block must fit within one factory-local calendar day")
    workstation = db.scalar(select(Workstation).where(Workstation.id == payload.workstation_id, Workstation.is_active.is_(True)).with_for_update())
    if workstation is None:
        raise HTTPException(status_code=404, detail="Active workstation not found")
    plan = db.get(ProductionPlan, payload.production_plan_id)
    if plan is None:
        raise HTTPException(status_code=404, detail="Production plan not found")
    order_item = db.get(OrderItem, plan.order_item_id)
    def as_utc_naive(value: datetime) -> datetime:
        if value.tzinfo is not None:
            return value.astimezone(timezone.utc).replace(tzinfo=None)
        return value
    if as_utc_naive(schedule_start_utc) < as_utc_naive(plan.planned_start_at) or as_utc_naive(schedule_end_utc) > as_utc_naive(plan.planned_end_at):
        raise HTTPException(status_code=422, detail="Schedule block must remain inside the production plan window")
    route_stage = db.scalar(select(ProductRouteStage).where(
        ProductRouteStage.product_id == order_item.product_id,
        ProductRouteStage.stage_code == payload.stage_code,
        ProductRouteStage.is_active.is_(True),
    ))
    if route_stage is None:
        raise HTTPException(status_code=422, detail="Stage is not part of the product's active routing")
    shift = db.scalar(select(FactoryShift).where(
        FactoryShift.weekday == local_start.weekday(),
        FactoryShift.is_active.is_(True),
        FactoryShift.start_time <= local_start.strftime("%H:%M"),
        FactoryShift.end_time >= local_end.strftime("%H:%M"),
    ))
    if shift is None:
        raise HTTPException(status_code=409, detail="No active shift covers this entire schedule block")
    overlaps = db.scalars(select(WorkstationSchedule).where(
        WorkstationSchedule.workstation_id == workstation.id,
        WorkstationSchedule.status == "scheduled",
        WorkstationSchedule.starts_at < schedule_end_utc,
        WorkstationSchedule.ends_at > schedule_start_utc,
    )).all()
    boundaries = []
    for booking in overlaps:
        boundaries.append((as_utc_naive(booking.starts_at), 1))
        boundaries.append((as_utc_naive(booking.ends_at), -1))
    boundaries.append((as_utc_naive(schedule_start_utc), 1))
    boundaries.append((as_utc_naive(schedule_end_utc), -1))
    active = 0
    peak = 0
    for _, delta in sorted(boundaries, key=lambda point: (point[0], point[1])):
        active += delta
        peak = max(peak, active)
    if peak > workstation.parallel_capacity:
        raise HTTPException(status_code=409, detail="Workstation capacity is fully booked during this time")
    if payload.operator_id:
        operator = db.get(FactoryOperator, payload.operator_id)
        if operator is None or not operator.is_active:
            raise HTTPException(status_code=404, detail="Active operator not found")
        if operator.skill_department.strip().lower() != workstation.department.strip().lower():
            raise HTTPException(status_code=422, detail="Operator skill department does not match workstation department")
        operator_conflict = db.scalar(select(WorkstationSchedule.id).where(
            WorkstationSchedule.operator_id == operator.id,
            WorkstationSchedule.status == "scheduled",
            WorkstationSchedule.starts_at < payload.ends_at,
            WorkstationSchedule.ends_at > payload.starts_at,
        ))
        if operator_conflict:
            raise HTTPException(status_code=409, detail="Operator already has an overlapping schedule")
    item = WorkstationSchedule(
        production_plan_id=plan.id, workstation_id=workstation.id,
        operator_id=payload.operator_id, stage_code=payload.stage_code,
        starts_at=schedule_start_utc, ends_at=schedule_end_utc,
        status="scheduled", created_by=user.id,
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return item

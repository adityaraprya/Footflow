import csv
import io
import json
from datetime import datetime
from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.dependencies import require_roles
from app.models import AuditEvent, User, UserRole

router = APIRouter(prefix="/audit", tags=["audit"])
AUDIT_ROLES = (UserRole.admin, UserRole.factory_staff)


def _audit_query(
    db: Session,
    action: str | None,
    entity_type: str | None,
    actor_id: str | None,
    order_id: str | None,
    pair_id: str | None,
    from_date: datetime | None,
    to_date: datetime | None,
):
    query = select(AuditEvent).order_by(AuditEvent.occurred_at.desc(), AuditEvent.id.desc())
    if action:
        query = query.where(AuditEvent.action == action)
    if entity_type:
        query = query.where(AuditEvent.entity_type == entity_type)
    if actor_id:
        query = query.where(AuditEvent.actor_id == actor_id)
    if order_id:
        query = query.where(AuditEvent.order_id == order_id)
    if pair_id:
        query = query.where(AuditEvent.pair_id == pair_id)
    if from_date:
        query = query.where(AuditEvent.occurred_at >= from_date)
    if to_date:
        query = query.where(AuditEvent.occurred_at <= to_date)
    return query


def _serialize(row: AuditEvent) -> dict:
    return {
        "id": row.id,
        "action": row.action,
        "entity_type": row.entity_type,
        "entity_id": row.entity_id,
        "actor_id": row.actor_id,
        "order_id": row.order_id,
        "pair_id": row.pair_id,
        "before": json.loads(row.before_json) if row.before_json else None,
        "after": json.loads(row.after_json) if row.after_json else None,
        "request_id": row.request_id,
        "occurred_at": row.occurred_at,
    }


@router.get("/events")
def list_audit_events(
    action: str | None = Query(default=None, max_length=80),
    entity_type: str | None = Query(default=None, max_length=80),
    actor_id: str | None = None,
    order_id: str | None = None,
    pair_id: str | None = None,
    from_date: datetime | None = None,
    to_date: datetime | None = None,
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0, le=100000),
    db: Session = Depends(get_db),
    user: User = Depends(require_roles(*AUDIT_ROLES)),
):
    if from_date and to_date and from_date > to_date:
        from fastapi import HTTPException
        raise HTTPException(status_code=422, detail="from_date must be before to_date")
    rows = db.scalars(_audit_query(
        db, action, entity_type, actor_id, order_id, pair_id, from_date, to_date
    ).offset(offset).limit(limit)).all()
    return {"items": [_serialize(row) for row in rows], "limit": limit, "offset": offset}


@router.get("/events/export.csv")
def export_audit_events(
    action: str | None = Query(default=None, max_length=80),
    entity_type: str | None = Query(default=None, max_length=80),
    actor_id: str | None = None,
    order_id: str | None = None,
    pair_id: str | None = None,
    from_date: datetime | None = None,
    to_date: datetime | None = None,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles(UserRole.admin)),
):
    if from_date and to_date and from_date > to_date:
        from fastapi import HTTPException
        raise HTTPException(status_code=422, detail="from_date must be before to_date")
    rows = db.scalars(_audit_query(
        db, action, entity_type, actor_id, order_id, pair_id, from_date, to_date
    ).limit(10000)).all()
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(["id", "occurred_at", "action", "entity_type", "entity_id", "actor_id", "order_id", "pair_id", "before", "after", "request_id"])
    for row in rows:
        item = _serialize(row)
        writer.writerow([
            item["id"], item["occurred_at"], item["action"], item["entity_type"],
            item["entity_id"], item["actor_id"], item["order_id"], item["pair_id"],
            json.dumps(item["before"], sort_keys=True), json.dumps(item["after"], sort_keys=True),
            item["request_id"],
        ])
    buffer.seek(0)
    return StreamingResponse(
        iter([buffer.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=footflow-audit-events.csv"},
    )

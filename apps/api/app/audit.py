import json
from typing import Any

from sqlalchemy.orm import Session

from app.models import AuditEvent


def record_audit(
    db: Session,
    *,
    action: str,
    entity_type: str,
    entity_id: str,
    actor_id: str | None,
    order_id: str | None = None,
    pair_id: str | None = None,
    before: dict[str, Any] | None = None,
    after: dict[str, Any] | None = None,
    request_id: str | None = None,
) -> AuditEvent:
    """Stage an audit row in the same transaction as the business operation."""
    row = AuditEvent(
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        actor_id=actor_id,
        order_id=order_id,
        pair_id=pair_id,
        before_json=json.dumps(before, sort_keys=True, default=str) if before is not None else None,
        after_json=json.dumps(after, sort_keys=True, default=str) if after is not None else None,
        request_id=request_id[:100] if request_id else None,
    )
    db.add(row)
    return row

import pytest
from sqlalchemy import select

from app.models import AuditEvent, UserRole


def test_audit_events_are_visible_to_factory_and_exportable_to_admin(
    client, db_session, make_user, auth_header
):
    staff = make_user(UserRole.factory_staff)
    admin = make_user(UserRole.admin)
    event = AuditEvent(
        action="quality.defect.resolved",
        entity_type="pair_defect",
        entity_id="defect-example-001",
        actor_id=staff.id,
        before_json='{"status":"open"}',
        after_json='{"status":"resolved"}',
        request_id="request-test-001",
    )
    db_session.add(event)
    db_session.commit()

    response = client.get(
        "/api/v1/audit/events?action=quality.defect.resolved&limit=20",
        headers=auth_header(staff),
    )
    assert response.status_code == 200, response.text
    payload = response.json()
    assert payload["items"][0]["action"] == "quality.defect.resolved"
    assert payload["items"][0]["before"] == {"status": "open"}
    assert payload["items"][0]["after"] == {"status": "resolved"}
    assert payload["items"][0]["request_id"] == "request-test-001"

    exported = client.get(
        "/api/v1/audit/events/export.csv",
        headers=auth_header(admin),
    )
    assert exported.status_code == 200
    assert exported.headers["content-type"].startswith("text/csv")
    assert "quality.defect.resolved" in exported.text


def test_buyers_cannot_access_internal_audit_records(
    client, make_buyer, auth_header
):
    buyer_user, _ = make_buyer("audit-access-buyer")
    response = client.get("/api/v1/audit/events", headers=auth_header(buyer_user))
    assert response.status_code == 403


def test_audit_event_cannot_be_updated_or_deleted(db_session, make_user):
    staff = make_user(UserRole.factory_staff)
    event = AuditEvent(
        action="production.stage_update.recorded",
        entity_type="production_event",
        entity_id="event-example-001",
        actor_id=staff.id,
    )
    db_session.add(event)
    db_session.commit()

    event.action = "tampered"
    with pytest.raises(ValueError, match="append-only"):
        db_session.flush()
    db_session.rollback()

    persisted = db_session.scalar(select(AuditEvent).where(AuditEvent.id == event.id))
    db_session.delete(persisted)
    with pytest.raises(ValueError, match="append-only"):
        db_session.flush()
    db_session.rollback()

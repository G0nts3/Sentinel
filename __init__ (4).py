import math
from datetime import datetime, timezone
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, desc, and_

from app.core.dependencies import get_db, require_analyst, require_viewer
from app.models.user import User
from app.models.security import Incident, IncidentStatus, IncidentSeverity, IncidentNote, Alert, NotificationType
from app.schemas.security import (
    IncidentCreate,
    IncidentUpdate,
    IncidentResponse,
    IncidentListResponse,
    IncidentNoteCreate,
    IncidentNoteResponse,
)
from app.services.ai_analyst import ai_analyst
from app.services.audit import log_action
from app.services.notifications import notify_admins_and_analysts, create_notification

router = APIRouter(prefix="/incidents", tags=["Incidents"])


def _add_timeline_entry(incident: Incident, action: str, user_id: int, details: str = "") -> None:
    timeline = incident.timeline or []
    timeline.append({
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "action": action,
        "user_id": user_id,
        "details": details,
    })
    incident.timeline = timeline


@router.get("/", response_model=IncidentListResponse)
async def list_incidents(
    page: int = Query(default=1, ge=1),
    size: int = Query(default=20, ge=1, le=100),
    status: Optional[IncidentStatus] = None,
    severity: Optional[IncidentSeverity] = None,
    assigned_to: Optional[int] = None,
    search: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_viewer),
):
    filters = []
    if status:
        filters.append(Incident.status == status)
    if severity:
        filters.append(Incident.severity == severity)
    if assigned_to:
        filters.append(Incident.assigned_to_id == assigned_to)
    if search:
        filters.append(Incident.title.ilike(f"%{search}%"))

    total_q = await db.execute(select(func.count()).select_from(Incident).where(and_(*filters)))
    total = total_q.scalar()

    offset = (page - 1) * size
    result = await db.execute(
        select(Incident)
        .where(and_(*filters))
        .order_by(desc(Incident.created_at))
        .offset(offset)
        .limit(size)
    )
    incidents = result.scalars().all()

    # Enrich with alert counts
    items = []
    for inc in incidents:
        alert_count_q = await db.execute(
            select(func.count()).select_from(Alert).where(Alert.incident_id == inc.id)
        )
        count = alert_count_q.scalar()
        resp = IncidentResponse.model_validate(inc)
        resp.alert_count = count
        items.append(resp)

    return IncidentListResponse(
        items=items,
        total=total,
        page=page,
        size=size,
        pages=math.ceil(total / size) if total > 0 else 1,
    )


@router.post("/", response_model=IncidentResponse, status_code=201)
async def create_incident(
    payload: IncidentCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_analyst),
):
    incident = Incident(**payload.model_dump())
    _add_timeline_entry(incident, "created", current_user.id, f"Incident created by {current_user.username}")

    # AI summary
    try:
        ai_result = await ai_analyst.analyze_incident({
            "title": payload.title,
            "severity": payload.severity.value,
            "status": IncidentStatus.OPEN.value,
            "description": payload.description,
            "alert_count": 0,
            "created_at": datetime.now(timezone.utc).isoformat(),
        })
        incident.ai_summary = ai_result.summary
    except Exception:
        pass

    db.add(incident)
    await db.flush()
    await log_action(db, "incident_created", current_user.id, "incident", str(incident.id))

    if payload.assigned_to_id:
        await create_notification(
            db=db,
            user_id=payload.assigned_to_id,
            notification_type=NotificationType.INCIDENT_ASSIGNED,
            title=f"Incident Assigned: {payload.title}",
            message=f"You have been assigned incident #{incident.id}",
            resource_type="incident",
            resource_id=incident.id,
        )

    return IncidentResponse.model_validate(incident)


@router.get("/{incident_id}", response_model=IncidentResponse)
async def get_incident(
    incident_id: int,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_viewer),
):
    result = await db.execute(select(Incident).where(Incident.id == incident_id))
    incident = result.scalar_one_or_none()
    if not incident:
        raise HTTPException(status_code=404, detail="Incident not found")

    alert_count_q = await db.execute(
        select(func.count()).select_from(Alert).where(Alert.incident_id == incident_id)
    )
    count = alert_count_q.scalar()
    resp = IncidentResponse.model_validate(incident)
    resp.alert_count = count
    return resp


@router.patch("/{incident_id}", response_model=IncidentResponse)
async def update_incident(
    incident_id: int,
    payload: IncidentUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_analyst),
):
    result = await db.execute(select(Incident).where(Incident.id == incident_id))
    incident = result.scalar_one_or_none()
    if not incident:
        raise HTTPException(status_code=404, detail="Incident not found")

    prev_status = incident.status

    for field, value in payload.model_dump(exclude_none=True).items():
        setattr(incident, field, value)

    if payload.status and payload.status != prev_status:
        _add_timeline_entry(
            incident, "status_changed", current_user.id,
            f"Status changed from {prev_status.value} to {payload.status.value}"
        )
        if payload.status == IncidentStatus.RESOLVED:
            incident.resolved_at = datetime.now(timezone.utc)
            await notify_admins_and_analysts(
                db=db,
                notification_type=NotificationType.INCIDENT_RESOLVED,
                title=f"✅ Incident Resolved: {incident.title}",
                message=f"Incident #{incident_id} has been resolved.",
                resource_type="incident",
                resource_id=incident_id,
            )

    if payload.assigned_to_id and payload.assigned_to_id != incident.assigned_to_id:
        _add_timeline_entry(incident, "reassigned", current_user.id, f"Assigned to user #{payload.assigned_to_id}")
        await create_notification(
            db=db,
            user_id=payload.assigned_to_id,
            notification_type=NotificationType.INCIDENT_ASSIGNED,
            title=f"Incident Assigned: {incident.title}",
            message=f"You have been assigned incident #{incident_id}",
            resource_type="incident",
            resource_id=incident_id,
        )

    await log_action(
        db, "incident_updated", current_user.id, "incident", str(incident_id),
        details=payload.model_dump(exclude_none=True),
    )
    await db.flush()
    return IncidentResponse.model_validate(incident)


@router.post("/{incident_id}/notes", response_model=IncidentNoteResponse, status_code=201)
async def add_note(
    incident_id: int,
    payload: IncidentNoteCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_analyst),
):
    result = await db.execute(select(Incident).where(Incident.id == incident_id))
    incident = result.scalar_one_or_none()
    if not incident:
        raise HTTPException(status_code=404, detail="Incident not found")

    note = IncidentNote(
        incident_id=incident_id,
        author_id=current_user.id,
        content=payload.content,
    )
    db.add(note)
    _add_timeline_entry(incident, "note_added", current_user.id, f"Note by {current_user.username}")
    await db.flush()
    await log_action(db, "note_added", current_user.id, "incident", str(incident_id))
    return note


@router.get("/{incident_id}/notes", response_model=list[IncidentNoteResponse])
async def list_notes(
    incident_id: int,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_viewer),
):
    result = await db.execute(
        select(IncidentNote)
        .where(IncidentNote.incident_id == incident_id)
        .order_by(IncidentNote.created_at)
    )
    return result.scalars().all()

import csv
import io
from datetime import datetime, timezone
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query, UploadFile, File, BackgroundTasks
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, desc, and_

from app.core.dependencies import get_db, require_analyst, require_viewer
from app.models.user import User
from app.models.event import LogEvent, EventSeverity
from app.models.security import Detection, Alert, AlertSeverity, AlertStatus
from app.schemas.security import LogEventCreate, LogEventResponse, EventListResponse
from app.services.detection_engine import detection_engine, DetectionContext
from app.services.ai_analyst import ai_analyst
import math

router = APIRouter(prefix="/events", tags=["Events"])


async def _process_event_detections(
    db: AsyncSession,
    event: LogEvent,
    recent_events: list,
) -> None:
    ctx = DetectionContext(recent_events)
    results = detection_engine.run(event, ctx)

    for result in results:
        detection = Detection(
            event_id=event.id,
            rule_name=result.rule_name,
            severity=result.severity,
            confidence=result.confidence,
            risk_score=result.risk_score,
            description=result.description,
            mitre_technique=result.mitre_technique,
            mitre_tactic=result.mitre_tactic,
        )

        # AI explanation
        try:
            ai_result = await ai_analyst.analyze_detection(
                result,
                {
                    "source_ip": event.source_ip,
                    "destination_ip": event.destination_ip,
                    "username": event.username,
                    "event_type": event.event_type,
                    "timestamp": str(event.timestamp),
                    "message": event.message,
                },
            )
            detection.ai_explanation = ai_result.explanation
            detection.ai_recommendations = ai_result.recommendations
        except Exception:
            pass

        db.add(detection)

        # Auto-create alert for high/critical detections
        if result.risk_score >= 60:
            alert = Alert(
                title=f"{result.rule_name.replace('_', ' ').title()} Detected",
                description=result.description,
                severity=AlertSeverity(result.severity.value),
                rule_name=result.rule_name,
                source_ip=event.source_ip,
                destination_ip=event.destination_ip,
                risk_score=result.risk_score,
            )
            db.add(alert)

    # Update event risk score
    if results:
        event.risk_score = max(r.risk_score for r in results)
    else:
        event.risk_score = detection_engine.compute_risk_score(event)

    await db.flush()


@router.post("/", response_model=LogEventResponse, status_code=201)
async def ingest_event(
    payload: LogEventCreate,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_analyst),
):
    event = LogEvent(**payload.model_dump())
    db.add(event)
    await db.flush()

    # Load recent events for context (last 50)
    recent_result = await db.execute(
        select(LogEvent)
        .where(LogEvent.source_ip == event.source_ip)
        .order_by(desc(LogEvent.timestamp))
        .limit(50)
    )
    recent = recent_result.scalars().all()

    await _process_event_detections(db, event, recent)
    return event


@router.post("/bulk", status_code=202)
async def ingest_bulk_events(
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_analyst),
):
    if not file.filename.endswith(".csv"):
        raise HTTPException(status_code=400, detail="Only CSV files are supported")

    content = await file.read()
    text = content.decode("utf-8")
    reader = csv.DictReader(io.StringIO(text))

    created = 0
    errors = []

    for i, row in enumerate(reader):
        try:
            ts = row.get("timestamp", "")
            event = LogEvent(
                timestamp=datetime.fromisoformat(ts) if ts else datetime.now(timezone.utc),
                source_ip=row.get("source_ip"),
                destination_ip=row.get("destination_ip"),
                username=row.get("username"),
                event_type=row.get("event_type", "unknown"),
                severity=EventSeverity(row.get("severity", "info").lower()),
                message=row.get("message", ""),
                source_port=int(row["source_port"]) if row.get("source_port") else None,
                destination_port=int(row["destination_port"]) if row.get("destination_port") else None,
            )
            event.risk_score = detection_engine.compute_risk_score(event)
            db.add(event)
            created += 1
        except Exception as e:
            errors.append({"row": i + 1, "error": str(e)})

    await db.flush()
    return {"created": created, "errors": errors[:10]}


@router.get("/", response_model=EventListResponse)
async def list_events(
    page: int = Query(default=1, ge=1),
    size: int = Query(default=20, ge=1, le=100),
    severity: Optional[EventSeverity] = None,
    event_type: Optional[str] = None,
    source_ip: Optional[str] = None,
    username: Optional[str] = None,
    search: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_viewer),
):
    filters = []
    if severity:
        filters.append(LogEvent.severity == severity)
    if event_type:
        filters.append(LogEvent.event_type == event_type)
    if source_ip:
        filters.append(LogEvent.source_ip == source_ip)
    if username:
        filters.append(LogEvent.username == username)
    if search:
        filters.append(LogEvent.message.ilike(f"%{search}%"))

    total_q = await db.execute(select(func.count()).select_from(LogEvent).where(and_(*filters)))
    total = total_q.scalar()

    offset = (page - 1) * size
    result = await db.execute(
        select(LogEvent)
        .where(and_(*filters))
        .order_by(desc(LogEvent.timestamp))
        .offset(offset)
        .limit(size)
    )
    events = result.scalars().all()

    return EventListResponse(
        items=events,
        total=total,
        page=page,
        size=size,
        pages=math.ceil(total / size) if total > 0 else 1,
    )


@router.get("/{event_id}", response_model=LogEventResponse)
async def get_event(
    event_id: int,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_viewer),
):
    result = await db.execute(select(LogEvent).where(LogEvent.id == event_id))
    event = result.scalar_one_or_none()
    if not event:
        raise HTTPException(status_code=404, detail="Event not found")
    return event

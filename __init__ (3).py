import math
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, desc, and_

from app.core.dependencies import get_db, require_analyst, require_viewer
from app.models.user import User
from app.models.security import Alert, AlertStatus, AlertSeverity
from app.schemas.security import AlertCreate, AlertUpdate, AlertResponse, AlertListResponse
from app.services.ai_analyst import ai_analyst
from app.services.audit import log_action
from app.services.notifications import notify_admins_and_analysts
from app.models.security import NotificationType

router = APIRouter(prefix="/alerts", tags=["Alerts"])


@router.get("/", response_model=AlertListResponse)
async def list_alerts(
    page: int = Query(default=1, ge=1),
    size: int = Query(default=20, ge=1, le=100),
    status: Optional[AlertStatus] = None,
    severity: Optional[AlertSeverity] = None,
    search: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_viewer),
):
    filters = []
    if status:
        filters.append(Alert.status == status)
    if severity:
        filters.append(Alert.severity == severity)
    if search:
        filters.append(Alert.title.ilike(f"%{search}%"))

    total_q = await db.execute(select(func.count()).select_from(Alert).where(and_(*filters)))
    total = total_q.scalar()

    offset = (page - 1) * size
    result = await db.execute(
        select(Alert)
        .where(and_(*filters))
        .order_by(desc(Alert.created_at))
        .offset(offset)
        .limit(size)
    )
    alerts = result.scalars().all()

    return AlertListResponse(
        items=alerts,
        total=total,
        page=page,
        size=size,
        pages=math.ceil(total / size) if total > 0 else 1,
    )


@router.post("/", response_model=AlertResponse, status_code=201)
async def create_alert(
    payload: AlertCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_analyst),
):
    alert = Alert(**payload.model_dump())

    # AI summary
    try:
        ai_result = await ai_analyst.summarize_alert(payload.model_dump())
        alert.ai_summary = ai_result.summary
    except Exception:
        pass

    db.add(alert)
    await db.flush()

    # Notify for high/critical
    if payload.severity in (AlertSeverity.HIGH, AlertSeverity.CRITICAL):
        await notify_admins_and_analysts(
            db=db,
            notification_type=NotificationType.ALERT_CREATED,
            title=f"🚨 {payload.severity.value.upper()} Alert: {payload.title}",
            message=payload.description[:200],
            resource_type="alert",
            resource_id=alert.id,
        )

    await log_action(db, "alert_created", current_user.id, "alert", str(alert.id))
    return alert


@router.get("/{alert_id}", response_model=AlertResponse)
async def get_alert(
    alert_id: int,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_viewer),
):
    result = await db.execute(select(Alert).where(Alert.id == alert_id))
    alert = result.scalar_one_or_none()
    if not alert:
        raise HTTPException(status_code=404, detail="Alert not found")
    return alert


@router.patch("/{alert_id}", response_model=AlertResponse)
async def update_alert(
    alert_id: int,
    payload: AlertUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_analyst),
):
    result = await db.execute(select(Alert).where(Alert.id == alert_id))
    alert = result.scalar_one_or_none()
    if not alert:
        raise HTTPException(status_code=404, detail="Alert not found")

    for field, value in payload.model_dump(exclude_none=True).items():
        setattr(alert, field, value)

    await log_action(
        db, "alert_updated", current_user.id, "alert", str(alert_id),
        details=payload.model_dump(exclude_none=True),
    )
    await db.flush()
    return alert


@router.delete("/{alert_id}", status_code=204)
async def delete_alert(
    alert_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_analyst),
):
    result = await db.execute(select(Alert).where(Alert.id == alert_id))
    alert = result.scalar_one_or_none()
    if not alert:
        raise HTTPException(status_code=404, detail="Alert not found")
    await db.delete(alert)
    await log_action(db, "alert_deleted", current_user.id, "alert", str(alert_id))

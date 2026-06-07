from datetime import datetime, timedelta, timezone
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, and_

from app.core.dependencies import get_db, require_viewer
from app.models.user import User
from app.models.event import LogEvent, EventSeverity
from app.models.security import Alert, AlertStatus, AlertSeverity, Incident, IncidentStatus, Detection

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])


@router.get("/kpis")
async def get_kpis(
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_viewer),
):
    now = datetime.now(timezone.utc)
    day_ago = now - timedelta(hours=24)

    total_events = (await db.execute(select(func.count()).select_from(LogEvent))).scalar()
    events_24h = (await db.execute(
        select(func.count()).select_from(LogEvent).where(LogEvent.ingested_at >= day_ago)
    )).scalar()
    active_alerts = (await db.execute(
        select(func.count()).select_from(Alert).where(Alert.status == AlertStatus.NEW)
    )).scalar()
    open_incidents = (await db.execute(
        select(func.count()).select_from(Incident).where(
            Incident.status.in_([IncidentStatus.OPEN, IncidentStatus.INVESTIGATING])
        )
    )).scalar()
    critical_threats = (await db.execute(
        select(func.count()).select_from(Alert).where(
            and_(Alert.severity == AlertSeverity.CRITICAL, Alert.status != AlertStatus.RESOLVED)
        )
    )).scalar()

    return {
        "total_events": total_events,
        "events_24h": events_24h,
        "active_alerts": active_alerts,
        "open_incidents": open_incidents,
        "critical_threats": critical_threats,
    }


@router.get("/events-over-time")
async def get_events_over_time(
    hours: int = 24,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_viewer),
):
    now = datetime.now(timezone.utc)
    data = []
    for i in range(hours - 1, -1, -1):
        start = now - timedelta(hours=i + 1)
        end = now - timedelta(hours=i)
        count = (await db.execute(
            select(func.count()).select_from(LogEvent).where(
                and_(LogEvent.ingested_at >= start, LogEvent.ingested_at < end)
            )
        )).scalar()
        data.append({
            "hour": start.strftime("%H:%M"),
            "timestamp": start.isoformat(),
            "count": count,
        })
    return data


@router.get("/severity-distribution")
async def get_severity_distribution(
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_viewer),
):
    result = await db.execute(
        select(Alert.severity, func.count().label("count"))
        .group_by(Alert.severity)
    )
    rows = result.all()
    return [{"severity": row.severity.value, "count": row.count} for row in rows]


@router.get("/threat-categories")
async def get_threat_categories(
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_viewer),
):
    result = await db.execute(
        select(Detection.rule_name, func.count().label("count"))
        .group_by(Detection.rule_name)
        .order_by(func.count().desc())
        .limit(10)
    )
    rows = result.all()
    return [{"rule": row.rule_name, "count": row.count} for row in rows]


@router.get("/recent-alerts")
async def get_recent_alerts(
    limit: int = 10,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_viewer),
):
    from sqlalchemy import desc
    result = await db.execute(
        select(Alert).order_by(desc(Alert.created_at)).limit(limit)
    )
    alerts = result.scalars().all()
    return [
        {
            "id": a.id,
            "title": a.title,
            "severity": a.severity.value,
            "status": a.status.value,
            "source_ip": a.source_ip,
            "risk_score": a.risk_score,
            "created_at": a.created_at.isoformat(),
        }
        for a in alerts
    ]


@router.get("/recent-incidents")
async def get_recent_incidents(
    limit: int = 10,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_viewer),
):
    from sqlalchemy import desc
    result = await db.execute(
        select(Incident).order_by(desc(Incident.created_at)).limit(limit)
    )
    incidents = result.scalars().all()
    return [
        {
            "id": i.id,
            "title": i.title,
            "severity": i.severity.value,
            "status": i.status.value,
            "created_at": i.created_at.isoformat(),
        }
        for i in incidents
    ]


@router.get("/threat-map")
async def get_threat_map(
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_viewer),
):
    """Return geo data for the threat map visualization."""
    from sqlalchemy import desc
    result = await db.execute(
        select(LogEvent)
        .where(
            LogEvent.latitude.isnot(None),
            LogEvent.longitude.isnot(None),
            LogEvent.risk_score >= 40,
        )
        .order_by(desc(LogEvent.ingested_at))
        .limit(200)
    )
    events = result.scalars().all()

    # Also return mock threat map data if no geo events
    points = [
        {
            "source_lat": e.latitude,
            "source_lon": e.longitude,
            "dest_lat": 37.7749,  # Mock US destination
            "dest_lon": -122.4194,
            "severity": e.severity.value,
            "event_type": e.event_type,
            "source_ip": e.source_ip,
            "risk_score": e.risk_score or 0,
        }
        for e in events
    ]

    # Supplement with mock data
    if len(points) < 10:
        import random
        mock_sources = [
            (55.75, 37.61, "RU"), (39.9, 116.4, "CN"), (35.68, 139.69, "JP"),
            (52.52, 13.40, "DE"), (48.85, 2.35, "FR"), (-23.55, -46.63, "BR"),
            (1.35, 103.82, "SG"), (28.61, 77.21, "IN"), (30.06, 31.25, "EG"),
        ]
        for lat, lon, country in random.sample(mock_sources, min(5, len(mock_sources))):
            points.append({
                "source_lat": lat + random.uniform(-2, 2),
                "source_lon": lon + random.uniform(-2, 2),
                "dest_lat": 37.7749,
                "dest_lon": -122.4194,
                "severity": random.choice(["high", "critical", "medium"]),
                "event_type": random.choice(["brute_force", "port_scan", "malware"]),
                "source_ip": f"mock-{country}",
                "risk_score": random.randint(40, 95),
            })

    return points

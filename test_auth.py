from datetime import datetime
from typing import Optional, List, Any
from pydantic import BaseModel, Field
from app.models.event import EventSeverity
from app.models.security import (
    DetectionSeverity,
    AlertStatus,
    AlertSeverity,
    IncidentStatus,
    IncidentSeverity,
)


# ─── Events ───────────────────────────────────────────────────────────────────

class LogEventCreate(BaseModel):
    timestamp: datetime
    source_ip: Optional[str] = None
    destination_ip: Optional[str] = None
    source_port: Optional[int] = None
    destination_port: Optional[int] = None
    username: Optional[str] = None
    event_type: str
    severity: EventSeverity = EventSeverity.INFO
    message: str
    raw_log: Optional[dict] = None
    source_hostname: Optional[str] = None
    destination_hostname: Optional[str] = None
    protocol: Optional[str] = None
    action: Optional[str] = None
    status: Optional[str] = None
    bytes_sent: Optional[int] = None
    bytes_received: Optional[int] = None
    country_code: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    tags: Optional[List[str]] = None


class LogEventResponse(LogEventCreate):
    id: int
    risk_score: Optional[float] = None
    ingested_at: datetime
    detections: List["DetectionResponse"] = []

    model_config = {"from_attributes": True}


class EventListResponse(BaseModel):
    items: List[LogEventResponse]
    total: int
    page: int
    size: int
    pages: int


# ─── Detections ───────────────────────────────────────────────────────────────

class DetectionResponse(BaseModel):
    id: int
    event_id: int
    rule_name: str
    severity: DetectionSeverity
    confidence: float
    risk_score: float
    description: str
    ai_explanation: Optional[str] = None
    ai_recommendations: Optional[List[str]] = None
    mitre_technique: Optional[str] = None
    mitre_tactic: Optional[str] = None
    created_at: datetime

    model_config = {"from_attributes": True}


# ─── Alerts ───────────────────────────────────────────────────────────────────

class AlertCreate(BaseModel):
    title: str
    description: str
    severity: AlertSeverity
    rule_name: Optional[str] = None
    source_ip: Optional[str] = None
    destination_ip: Optional[str] = None
    risk_score: Optional[float] = None


class AlertUpdate(BaseModel):
    status: Optional[AlertStatus] = None
    false_positive: Optional[bool] = None
    incident_id: Optional[int] = None


class AlertResponse(BaseModel):
    id: int
    title: str
    description: str
    severity: AlertSeverity
    status: AlertStatus
    rule_name: Optional[str] = None
    source_ip: Optional[str] = None
    destination_ip: Optional[str] = None
    risk_score: Optional[float] = None
    ai_summary: Optional[str] = None
    false_positive: bool
    incident_id: Optional[int] = None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class AlertListResponse(BaseModel):
    items: List[AlertResponse]
    total: int
    page: int
    size: int
    pages: int


# ─── Incidents ────────────────────────────────────────────────────────────────

class IncidentCreate(BaseModel):
    title: str
    description: str
    severity: IncidentSeverity
    assigned_to_id: Optional[int] = None
    tags: Optional[List[str]] = None


class IncidentUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    status: Optional[IncidentStatus] = None
    severity: Optional[IncidentSeverity] = None
    assigned_to_id: Optional[int] = None
    tags: Optional[List[str]] = None


class IncidentNoteCreate(BaseModel):
    content: str


class IncidentNoteResponse(BaseModel):
    id: int
    incident_id: int
    author_id: int
    content: str
    created_at: datetime

    model_config = {"from_attributes": True}


class IncidentResponse(BaseModel):
    id: int
    title: str
    description: str
    status: IncidentStatus
    severity: IncidentSeverity
    assigned_to_id: Optional[int] = None
    ai_summary: Optional[str] = None
    timeline: Optional[List[Any]] = None
    tags: Optional[List[str]] = None
    created_at: datetime
    updated_at: datetime
    resolved_at: Optional[datetime] = None
    notes: List[IncidentNoteResponse] = []
    alert_count: int = 0

    model_config = {"from_attributes": True}


class IncidentListResponse(BaseModel):
    items: List[IncidentResponse]
    total: int
    page: int
    size: int
    pages: int


# ─── Pagination ───────────────────────────────────────────────────────────────

class PaginationParams(BaseModel):
    page: int = Field(default=1, ge=1)
    size: int = Field(default=20, ge=1, le=100)

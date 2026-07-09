from pydantic import BaseModel, Field
from typing import Optional, Any
from datetime import datetime
from enum import Enum


class AuditStatus(str, Enum):
    pending = "pending"
    running = "running"
    completed = "completed"
    failed = "failed"
    cancelled = "cancelled"


class AuditPhase(str, Enum):
    phase1 = "phase1"
    phase2 = "phase2"
    phase3 = "phase3"
    generating = "generating"


class ConnectionCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    host: str = Field(..., min_length=1)
    port: int = Field(5432, ge=1, le=65535)
    database: str = Field(..., min_length=1)
    user: str = Field(..., min_length=1)
    password: str = Field(default="")


class ConnectionResponse(BaseModel):
    id: int
    name: str
    host: str
    port: int
    database: str
    user: str
    created_at: datetime

    class Config:
        from_attributes = True


class AuditThresholds(BaseModel):
    pgstatindex_min_size_mb: int = Field(512, ge=1)
    pgstattuple_top_n: int = Field(50, ge=1, le=500)
    bloat_threshold_pct: int = Field(30, ge=1, le=100)
    dead_tuple_threshold: int = Field(10000, ge=0)
    unused_index_min_size_mb: int = Field(10, ge=0)
    top_n: int = Field(50, ge=1, le=500)


class AuditRunRequest(BaseModel):
    connection_id: Optional[int] = None
    host: Optional[str] = None
    port: Optional[int] = 5432
    database: Optional[str] = None
    user: Optional[str] = None
    password: Optional[str] = None
    thresholds: AuditThresholds = AuditThresholds()


class AuditProgress(BaseModel):
    audit_id: str
    status: AuditStatus
    phase: Optional[AuditPhase] = None
    current_script: Optional[str] = None
    scripts_done: int = 0
    scripts_total: int = 30
    message: Optional[str] = None
    started_at: Optional[datetime] = None
    finished_at: Optional[datetime] = None
    error: Optional[str] = None


class AuditListItem(BaseModel):
    audit_id: str
    status: AuditStatus
    host: str
    database: str
    started_at: Optional[datetime] = None
    finished_at: Optional[datetime] = None


class ReportSummary(BaseModel):
    total_db_size_bytes: Optional[int] = None
    total_indexes: Optional[int] = None
    bloated_indexes: Optional[int] = None
    estimated_savings_bytes: Optional[int] = None
    unused_indexes: Optional[int] = None
    tables_needing_vacuum: Optional[int] = None
    tables_needing_analyze: Optional[int] = None
    xid_wraparound_risk: Optional[int] = None

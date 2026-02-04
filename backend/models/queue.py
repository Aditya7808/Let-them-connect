"""
Invite Automator Backend - Queue Models
Data models for connection queue and scheduling.
"""

from pydantic import BaseModel, Field
from typing import Optional, List
from enum import Enum
from datetime import datetime
import uuid


class QueueItemStatus(str, Enum):
    """Status of a queue item."""
    QUEUED = "queued"           # In queue, not yet scheduled
    SCHEDULED = "scheduled"     # Has a scheduled time
    PROCESSING = "processing"   # Currently being processed
    SENT = "sent"               # Connection request sent
    ACCEPTED = "accepted"       # Connection accepted
    DECLINED = "declined"       # Connection declined/withdrawn
    FAILED = "failed"           # Failed to send
    CANCELLED = "cancelled"     # Manually cancelled


class QueueItemBase(BaseModel):
    """Base queue item for creating new items."""
    contact_name: str = Field(..., description="Contact's full name")
    contact_title: Optional[str] = Field(None, description="Job title")
    contact_company: Optional[str] = Field(None, description="Company name")
    contact_email: Optional[str] = Field(None, description="Email address")
    linkedin_url: Optional[str] = Field(None, description="LinkedIn profile URL")
    priority_score: int = Field(default=50, ge=0, le=100, description="Priority score 0-100")
    connection_note: str = Field(..., description="Personalized connection message")
    event_name: Optional[str] = Field(None, description="Event name for context")


class QueueItem(QueueItemBase):
    """Full queue item with metadata."""
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    status: QueueItemStatus = Field(default=QueueItemStatus.QUEUED)
    created_at: datetime = Field(default_factory=datetime.utcnow)
    scheduled_for: Optional[datetime] = Field(None, description="When to send")
    sent_at: Optional[datetime] = Field(None, description="When actually sent")
    retry_count: int = Field(default=0, description="Number of retry attempts")
    error_message: Optional[str] = Field(None, description="Error if failed")
    
    class Config:
        from_attributes = True


class QueueStats(BaseModel):
    """Queue statistics."""
    total: int = 0
    queued: int = 0
    scheduled: int = 0
    sent_today: int = 0
    sent_total: int = 0
    accepted: int = 0
    failed: int = 0
    acceptance_rate: float = 0.0
    daily_limit: int = 20
    remaining_today: int = 20


class ScheduleConfig(BaseModel):
    """Configuration for scheduling behavior."""
    daily_limit: int = Field(default=20, description="Max connections per day")
    start_hour: int = Field(default=9, ge=0, le=23, description="Start hour (24h)")
    end_hour: int = Field(default=17, ge=0, le=23, description="End hour (24h)")
    min_delay_minutes: int = Field(default=15, description="Min delay between sends")
    max_delay_minutes: int = Field(default=45, description="Max delay between sends")
    randomize: bool = Field(default=True, description="Add random delay")
    timezone: str = Field(default="Asia/Kolkata", description="Timezone for scheduling")
    pause_on_weekends: bool = Field(default=True, description="Don't send on weekends")


class AddToQueueRequest(BaseModel):
    """Request to add contacts to queue."""
    contacts: List[QueueItemBase]
    event_name: Optional[str] = None
    schedule_config: Optional[ScheduleConfig] = None


class AddToQueueResponse(BaseModel):
    """Response after adding to queue."""
    added: int
    scheduled: int
    estimated_completion_days: int
    first_scheduled: Optional[datetime] = None
    queue_stats: QueueStats


class QueueStatusResponse(BaseModel):
    """Response for queue status."""
    stats: QueueStats
    today_scheduled: List[QueueItem]
    recent_activity: List[QueueItem]
    is_paused: bool = False

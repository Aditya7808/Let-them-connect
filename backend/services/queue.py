"""
Invite Automator Backend - Queue Service
Manages the connection queue with rate limiting and scheduling.
"""

import random
import logging
from datetime import datetime, timedelta
from typing import List, Optional, Tuple
from sqlalchemy import Column, String, Integer, DateTime, Text, Enum as SQLEnum
from sqlalchemy.orm import Session

from database import Base, SessionLocal
from models.queue import (
    QueueItemStatus, 
    QueueItemBase, 
    QueueItem, 
    QueueStats,
    ScheduleConfig,
    AddToQueueResponse
)

logger = logging.getLogger(__name__)


# ============================================================
# Database Model
# ============================================================

class QueueItemDB(Base):
    """SQLAlchemy model for queue items."""
    __tablename__ = "queue_items"
    
    id = Column(String, primary_key=True)
    contact_name = Column(String, nullable=False)
    contact_title = Column(String, nullable=True)
    contact_company = Column(String, nullable=True)
    contact_email = Column(String, nullable=True)
    linkedin_url = Column(String, nullable=True)
    priority_score = Column(Integer, default=50)
    connection_note = Column(Text, nullable=False)
    event_name = Column(String, nullable=True)
    status = Column(String, default=QueueItemStatus.QUEUED.value)
    created_at = Column(DateTime, default=datetime.utcnow)
    scheduled_for = Column(DateTime, nullable=True)
    sent_at = Column(DateTime, nullable=True)
    retry_count = Column(Integer, default=0)
    error_message = Column(Text, nullable=True)
    
    def to_pydantic(self) -> QueueItem:
        """Convert to Pydantic model."""
        return QueueItem(
            id=self.id,
            contact_name=self.contact_name,
            contact_title=self.contact_title,
            contact_company=self.contact_company,
            contact_email=self.contact_email,
            linkedin_url=self.linkedin_url,
            priority_score=self.priority_score,
            connection_note=self.connection_note,
            event_name=self.event_name,
            status=QueueItemStatus(self.status),
            created_at=self.created_at,
            scheduled_for=self.scheduled_for,
            sent_at=self.sent_at,
            retry_count=self.retry_count,
            error_message=self.error_message
        )


# ============================================================
# Queue Service
# ============================================================

class QueueService:
    """
    Production-ready queue service for managing connection requests.
    
    Features:
    - Rate limiting (20/day default)
    - Priority-based scheduling
    - Human-like timing with randomization
    - Persistent storage with SQLite
    - Redis-ready for distributed scaling
    """
    
    DEFAULT_CONFIG = ScheduleConfig()
    
    def __init__(self, config: Optional[ScheduleConfig] = None):
        self.config = config or self.DEFAULT_CONFIG
        self._is_paused = False
    
    def add_to_queue(
        self, 
        contacts: List[QueueItemBase],
        event_name: Optional[str] = None,
        config: Optional[ScheduleConfig] = None
    ) -> AddToQueueResponse:
        """
        Add contacts to the queue and schedule them.
        
        Contacts are scheduled based on:
        1. Priority score (higher first)
        2. Daily limit (default 20)
        3. Working hours (9am-5pm)
        4. Random delays for human-like behavior
        """
        if config:
            self.config = config
        
        db = SessionLocal()
        try:
            import uuid
            
            added_items = []
            
            # Sort by priority (highest first)
            sorted_contacts = sorted(contacts, key=lambda c: c.priority_score, reverse=True)
            
            for contact in sorted_contacts:
                item = QueueItemDB(
                    id=str(uuid.uuid4()),
                    contact_name=contact.contact_name,
                    contact_title=contact.contact_title,
                    contact_company=contact.contact_company,
                    contact_email=contact.contact_email,
                    linkedin_url=contact.linkedin_url,
                    priority_score=contact.priority_score,
                    connection_note=contact.connection_note,
                    event_name=event_name or contact.event_name,
                    status=QueueItemStatus.QUEUED.value
                )
                db.add(item)
                added_items.append(item)
            
            db.commit()
            
            # Schedule all queued items
            scheduled_count, first_scheduled = self._schedule_queued_items(db)
            
            # Calculate estimated completion
            total_queued = self._count_by_status(db, QueueItemStatus.QUEUED) + \
                          self._count_by_status(db, QueueItemStatus.SCHEDULED)
            estimated_days = max(1, (total_queued + self.config.daily_limit - 1) // self.config.daily_limit)
            
            stats = self.get_stats(db)
            
            return AddToQueueResponse(
                added=len(added_items),
                scheduled=scheduled_count,
                estimated_completion_days=estimated_days,
                first_scheduled=first_scheduled,
                queue_stats=stats
            )
        
        finally:
            db.close()
    
    def _schedule_queued_items(self, db: Session) -> Tuple[int, Optional[datetime]]:
        """Schedule queued items based on priority and rate limits."""
        
        # Get all queued items ordered by priority
        queued = db.query(QueueItemDB).filter(
            QueueItemDB.status == QueueItemStatus.QUEUED.value
        ).order_by(QueueItemDB.priority_score.desc()).all()
        
        if not queued:
            return 0, None
        
        # Get today's scheduled count
        today_start = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
        today_scheduled = db.query(QueueItemDB).filter(
            QueueItemDB.scheduled_for >= today_start,
            QueueItemDB.status.in_([
                QueueItemStatus.SCHEDULED.value,
                QueueItemStatus.SENT.value
            ])
        ).count()
        
        remaining_today = max(0, self.config.daily_limit - today_scheduled)
        
        # Calculate next available slot
        last_scheduled = db.query(QueueItemDB).filter(
            QueueItemDB.scheduled_for.isnot(None)
        ).order_by(QueueItemDB.scheduled_for.desc()).first()
        
        if last_scheduled and last_scheduled.scheduled_for:
            next_slot = last_scheduled.scheduled_for
        else:
            next_slot = self._get_next_work_time(datetime.now())
        
        scheduled_count = 0
        first_scheduled = None
        current_day_count = today_scheduled
        
        for item in queued:
            # Calculate next slot with randomization
            delay_minutes = random.randint(
                self.config.min_delay_minutes,
                self.config.max_delay_minutes
            ) if self.config.randomize else self.config.min_delay_minutes
            
            next_slot = next_slot + timedelta(minutes=delay_minutes)
            
            # Check if we've exceeded daily limit
            slot_day = next_slot.date()
            if slot_day == today_start.date():
                if current_day_count >= self.config.daily_limit:
                    # Move to next work day
                    next_slot = self._get_next_work_time(
                        datetime.combine(slot_day + timedelta(days=1), datetime.min.time())
                    )
                    current_day_count = 0
            
            # Ensure within working hours
            next_slot = self._ensure_work_hours(next_slot)
            
            item.scheduled_for = next_slot
            item.status = QueueItemStatus.SCHEDULED.value
            
            if first_scheduled is None:
                first_scheduled = next_slot
            
            scheduled_count += 1
            current_day_count += 1
        
        db.commit()
        
        return scheduled_count, first_scheduled
    
    def _get_next_work_time(self, from_time: datetime) -> datetime:
        """Get the next available work time slot."""
        result = from_time
        
        # Skip weekends if configured
        if self.config.pause_on_weekends:
            while result.weekday() >= 5:  # Saturday = 5, Sunday = 6
                result = result + timedelta(days=1)
        
        # Ensure within work hours
        if result.hour < self.config.start_hour:
            result = result.replace(hour=self.config.start_hour, minute=0, second=0)
        elif result.hour >= self.config.end_hour:
            result = result + timedelta(days=1)
            result = result.replace(hour=self.config.start_hour, minute=0, second=0)
            
            # Skip weekends again after day change
            if self.config.pause_on_weekends:
                while result.weekday() >= 5:
                    result = result + timedelta(days=1)
        
        return result
    
    def _ensure_work_hours(self, dt: datetime) -> datetime:
        """Ensure datetime falls within work hours."""
        if dt.hour < self.config.start_hour:
            dt = dt.replace(hour=self.config.start_hour, minute=0)
        elif dt.hour >= self.config.end_hour:
            dt = dt + timedelta(days=1)
            dt = dt.replace(hour=self.config.start_hour, minute=0)
        
        # Skip weekends
        if self.config.pause_on_weekends:
            while dt.weekday() >= 5:
                dt = dt + timedelta(days=1)
        
        return dt
    
    def get_stats(self, db: Optional[Session] = None) -> QueueStats:
        """Get queue statistics."""
        close_db = False
        if db is None:
            db = SessionLocal()
            close_db = True
        
        try:
            total = db.query(QueueItemDB).count()
            queued = self._count_by_status(db, QueueItemStatus.QUEUED)
            scheduled = self._count_by_status(db, QueueItemStatus.SCHEDULED)
            sent_total = self._count_by_status(db, QueueItemStatus.SENT)
            accepted = self._count_by_status(db, QueueItemStatus.ACCEPTED)
            failed = self._count_by_status(db, QueueItemStatus.FAILED)
            
            # Count sent today
            today_start = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
            sent_today = db.query(QueueItemDB).filter(
                QueueItemDB.sent_at >= today_start,
                QueueItemDB.status == QueueItemStatus.SENT.value
            ).count()
            
            # Calculate acceptance rate
            if sent_total > 0:
                acceptance_rate = round((accepted / sent_total) * 100, 1)
            else:
                acceptance_rate = 0.0
            
            remaining = max(0, self.config.daily_limit - sent_today)
            
            return QueueStats(
                total=total,
                queued=queued,
                scheduled=scheduled,
                sent_today=sent_today,
                sent_total=sent_total,
                accepted=accepted,
                failed=failed,
                acceptance_rate=acceptance_rate,
                daily_limit=self.config.daily_limit,
                remaining_today=remaining
            )
        
        finally:
            if close_db:
                db.close()
    
    def _count_by_status(self, db: Session, status: QueueItemStatus) -> int:
        """Count items by status."""
        return db.query(QueueItemDB).filter(
            QueueItemDB.status == status.value
        ).count()
    
    def get_today_scheduled(self) -> List[QueueItem]:
        """Get items scheduled for today."""
        db = SessionLocal()
        try:
            today_start = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
            today_end = today_start + timedelta(days=1)
            
            items = db.query(QueueItemDB).filter(
                QueueItemDB.scheduled_for >= today_start,
                QueueItemDB.scheduled_for < today_end
            ).order_by(QueueItemDB.scheduled_for.asc()).all()
            
            return [item.to_pydantic() for item in items]
        finally:
            db.close()
    
    def get_recent_activity(self, limit: int = 10) -> List[QueueItem]:
        """Get recent activity (sent, accepted, failed)."""
        db = SessionLocal()
        try:
            items = db.query(QueueItemDB).filter(
                QueueItemDB.status.in_([
                    QueueItemStatus.SENT.value,
                    QueueItemStatus.ACCEPTED.value,
                    QueueItemStatus.FAILED.value
                ])
            ).order_by(QueueItemDB.sent_at.desc()).limit(limit).all()
            
            return [item.to_pydantic() for item in items]
        finally:
            db.close()
    
    def pause_queue(self) -> bool:
        """Pause the queue."""
        self._is_paused = True
        return True
    
    def resume_queue(self) -> bool:
        """Resume the queue."""
        self._is_paused = False
        return True
    
    @property
    def is_paused(self) -> bool:
        return self._is_paused
    
    def cancel_item(self, item_id: str) -> bool:
        """Cancel a queued/scheduled item."""
        db = SessionLocal()
        try:
            item = db.query(QueueItemDB).filter(QueueItemDB.id == item_id).first()
            if item and item.status in [QueueItemStatus.QUEUED.value, QueueItemStatus.SCHEDULED.value]:
                item.status = QueueItemStatus.CANCELLED.value
                db.commit()
                return True
            return False
        finally:
            db.close()
    
    def mark_as_sent(self, item_id: str) -> bool:
        """Mark an item as sent."""
        db = SessionLocal()
        try:
            item = db.query(QueueItemDB).filter(QueueItemDB.id == item_id).first()
            if item:
                item.status = QueueItemStatus.SENT.value
                item.sent_at = datetime.utcnow()
                db.commit()
                return True
            return False
        finally:
            db.close()
    
    def mark_as_accepted(self, item_id: str) -> bool:
        """Mark an item as accepted."""
        db = SessionLocal()
        try:
            item = db.query(QueueItemDB).filter(QueueItemDB.id == item_id).first()
            if item:
                item.status = QueueItemStatus.ACCEPTED.value
                db.commit()
                return True
            return False
        finally:
            db.close()


# Singleton instance
_queue_service: Optional[QueueService] = None


def get_queue_service(config: Optional[ScheduleConfig] = None) -> QueueService:
    """Get the queue service singleton."""
    global _queue_service
    if _queue_service is None or config:
        _queue_service = QueueService(config)
    return _queue_service

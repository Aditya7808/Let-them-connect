"""
Invite Automator Backend - Celery Worker Configuration
Background task processing with Celery and Redis.
"""

import os
import logging
from celery import Celery
from datetime import datetime, timedelta

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Redis URL (default to localhost)
REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")

# Create Celery app
celery_app = Celery(
    "invite_automator",
    broker=REDIS_URL,
    backend=REDIS_URL,
    include=["celery_worker"]
)

# Celery configuration
celery_app.conf.update(
    # Task settings
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    result_expires=3600,  # Results expire after 1 hour
    
    # Time settings
    timezone="Asia/Kolkata",
    enable_utc=True,
    
    # Worker settings
    worker_prefetch_multiplier=1,  # One task at a time for rate limiting
    worker_concurrency=1,  # Single worker for sequential processing
    
    # Beat scheduler for periodic tasks
    beat_schedule={
        "process-scheduled-connections": {
            "task": "celery_worker.process_scheduled_connections",
            "schedule": 60.0,  # Check every minute
        },
        "cleanup-old-records": {
            "task": "celery_worker.cleanup_old_records",
            "schedule": 86400.0,  # Once per day
        },
    },
)


# ============================================================
# Celery Tasks
# ============================================================

@celery_app.task(bind=True, max_retries=3)
def process_scheduled_connections(self):
    """
    Process any connections that are scheduled for now.
    This task runs every minute and checks for due items.
    """
    from services.queue import get_queue_service, SessionLocal, QueueItemDB, QueueItemStatus
    
    service = get_queue_service()
    
    if service.is_paused:
        logger.info("Queue is paused, skipping processing")
        return {"status": "paused", "processed": 0}
    
    db = SessionLocal()
    try:
        now = datetime.utcnow()
        
        # Find items scheduled for processing
        due_items = db.query(QueueItemDB).filter(
            QueueItemDB.status == QueueItemStatus.SCHEDULED.value,
            QueueItemDB.scheduled_for <= now
        ).order_by(QueueItemDB.scheduled_for.asc()).limit(5).all()
        
        processed = 0
        for item in due_items:
            try:
                # Mark as processing
                item.status = QueueItemStatus.PROCESSING.value
                db.commit()
                
                # Process the connection (simulate for now)
                # In production, this would call LinkedIn API or automation
                success = process_single_connection.delay(item.id)
                
                processed += 1
                
            except Exception as e:
                logger.error(f"Error processing item {item.id}: {e}")
                item.status = QueueItemStatus.FAILED.value
                item.error_message = str(e)
                item.retry_count += 1
                db.commit()
        
        return {"status": "success", "processed": processed}
    
    finally:
        db.close()


@celery_app.task(bind=True, max_retries=3)
def process_single_connection(self, item_id: str):
    """
    Process a single connection request using Playwright automation.
    """
    import random
    import asyncio
    from services.queue import SessionLocal, QueueItemDB, QueueItemStatus
    from services.linkedin_automation import get_linkedin_automation, ConnectionStatus
    
    db = SessionLocal()
    automation = None
    
    try:
        item = db.query(QueueItemDB).filter(QueueItemDB.id == item_id).first()
        
        if not item:
            return {"status": "error", "message": "Item not found"}
        
        # Check if we have a LinkedIn URL
        if not item.linkedin_url:
            item.status = QueueItemStatus.FAILED.value
            item.error_message = "No LinkedIn URL provided"
            db.commit()
            return {"status": "failed", "message": "No LinkedIn URL"}

        # Initialize automation
        # We run in headless mode for background workers
        automation = get_linkedin_automation(headless=True)
        
        # We need to run async code in this sync task
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        
        try:
            # Check login status
            if not automation._logged_in:
                # Try to load cookies
                is_logged_in = loop.run_until_complete(automation._load_cookies())
                if not is_logged_in:
                    # If still not logged in, we can't proceed
                    item.status = QueueItemStatus.FAILED.value
                    item.error_message = "LinkedIn login required. Please log in via the dashboard."
                    db.commit()
                    return {"status": "failed", "message": "Login required"}
            
            # Send connection request
            logger.info(f"Sending connection request to {item.contact_name} ({item.linkedin_url})")
            
            # Start browser if not running
            if not automation.browser:
                loop.run_until_complete(automation.start())
            
            result = loop.run_until_complete(automation.send_connection_request(
                linkedin_url=item.linkedin_url,
                note=item.connection_note
            ))
            
            # Handle result
            if result.status == ConnectionStatus.SUCCESS:
                item.status = QueueItemStatus.SENT.value
                item.sent_at = datetime.utcnow()
                logger.info(f"Successfully sent connection to {item.contact_name}")
                
            elif result.status == ConnectionStatus.ALREADY_CONNECTED:
                item.status = QueueItemStatus.ACCEPTED.value  # Auto-complete if connected
                item.sent_at = datetime.utcnow()
                item.error_message = "Already connected"
                logger.info(f"Already connected with {item.contact_name}")
                
            elif result.status == ConnectionStatus.PENDING:
                item.status = QueueItemStatus.SENT.value
                item.sent_at = datetime.utcnow()
                item.error_message = "Request was already pending"
                logger.info(f"Connection pending for {item.contact_name}")
                
            elif result.status == ConnectionStatus.RATE_LIMITED:
                # Critical: Pause the queue if rate limited
                item.status = QueueItemStatus.QUEUED.value # Return to queue
                item.scheduled_for = datetime.utcnow() + timedelta(days=1) # Reschedule for tomorrow
                item.error_message = "Rate limited by LinkedIn"
                
                # We should probably pause the global queue here too, but let's just reschedule this item for now
                logger.warning(f"Rate limit hit for {item.contact_name}")
                
            else:
                item.status = QueueItemStatus.FAILED.value
                item.error_message = result.message
                item.retry_count += 1
                logger.warning(f"Failed to send to {item.contact_name}: {result.message}")
            
            db.commit()
            return {
                "status": result.status.value,
                "item_id": item_id,
                "contact": item.contact_name,
                "message": result.message
            }
            
        finally:
            # We don't necessarily want to close the browser every time if we have high volume,
            # but for 20/day it's safer to clean up to avoid memory leaks.
            # loop.run_until_complete(automation.stop())
            loop.close()

    except Exception as e:
        logger.exception(f"Error in process_single_connection: {e}")
        # Retry logic handled by Celery
        raise self.retry(exc=e, countdown=300) # Retry after 5 minutes
    
    finally:
        db.close()



@celery_app.task
def cleanup_old_records():
    """Clean up old queue records (older than 90 days)."""
    from services.queue import SessionLocal, QueueItemDB, QueueItemStatus
    
    db = SessionLocal()
    try:
        cutoff = datetime.utcnow() - timedelta(days=90)
        
        deleted = db.query(QueueItemDB).filter(
            QueueItemDB.created_at < cutoff,
            QueueItemDB.status.in_([
                QueueItemStatus.SENT.value,
                QueueItemStatus.ACCEPTED.value,
                QueueItemStatus.CANCELLED.value
            ])
        ).delete()
        
        db.commit()
        
        logger.info(f"Cleaned up {deleted} old records")
        return {"deleted": deleted}
    
    finally:
        db.close()


@celery_app.task
def simulate_acceptance(item_id: str, accept: bool = True):
    """
    Simulate a connection being accepted or declined.
    Used for testing/demo purposes.
    """
    from services.queue import SessionLocal, QueueItemDB, QueueItemStatus
    
    db = SessionLocal()
    try:
        item = db.query(QueueItemDB).filter(QueueItemDB.id == item_id).first()
        
        if not item:
            return {"status": "error", "message": "Item not found"}
        
        if item.status != QueueItemStatus.SENT.value:
            return {"status": "error", "message": "Item not in SENT status"}
        
        if accept:
            item.status = QueueItemStatus.ACCEPTED.value
            logger.info(f"Connection accepted by {item.contact_name}")
        else:
            item.status = QueueItemStatus.DECLINED.value
            logger.info(f"Connection declined by {item.contact_name}")
        
        db.commit()
        
        return {
            "status": "accepted" if accept else "declined",
            "item_id": item_id
        }
    
    finally:
        db.close()


if __name__ == "__main__":
    celery_app.start()

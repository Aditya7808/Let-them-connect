"""
Invite Automator Backend - Queue API Routes
Handles queue management and status endpoints.
"""

import logging
from typing import List, Optional

from fastapi import APIRouter, HTTPException, Depends
from sqlalchemy.orm import Session

from database import get_db, init_db
from models.queue import (
    QueueItemBase,
    QueueItem,
    QueueStats,
    ScheduleConfig,
    AddToQueueRequest,
    AddToQueueResponse,
    QueueStatusResponse,
    QueueItemStatus
)
from services.queue import get_queue_service, QueueService

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/queue", tags=["queue"])

# Initialize database on import
init_db()


def get_service() -> QueueService:
    """Dependency to get queue service."""
    return get_queue_service()


# ============================================================
# Queue Management Endpoints
# ============================================================

@router.post("/add", response_model=AddToQueueResponse)
async def add_to_queue(
    request: AddToQueueRequest,
    service: QueueService = Depends(get_service)
):
    """
    Add contacts to the connection queue.
    
    Contacts will be scheduled based on priority with rate limiting.
    Higher priority contacts are scheduled first.
    """
    if not request.contacts:
        raise HTTPException(status_code=400, detail="No contacts provided")
    
    result = service.add_to_queue(
        contacts=request.contacts,
        event_name=request.event_name,
        config=request.schedule_config
    )
    
    logger.info(f"Added {result.added} contacts to queue")
    
    return result


@router.get("/status", response_model=QueueStatusResponse)
async def get_queue_status(
    service: QueueService = Depends(get_service)
):
    """
    Get current queue status and statistics.
    
    Returns:
    - Queue stats (total, pending, sent, etc.)
    - Today's scheduled items
    - Recent activity
    """
    stats = service.get_stats()
    today_scheduled = service.get_today_scheduled()
    recent = service.get_recent_activity()
    
    return QueueStatusResponse(
        stats=stats,
        today_scheduled=today_scheduled,
        recent_activity=recent,
        is_paused=service.is_paused
    )


@router.get("/stats", response_model=QueueStats)
async def get_queue_stats(
    service: QueueService = Depends(get_service)
):
    """Get queue statistics only."""
    return service.get_stats()


@router.get("/today", response_model=List[QueueItem])
async def get_today_scheduled(
    service: QueueService = Depends(get_service)
):
    """Get items scheduled for today."""
    return service.get_today_scheduled()


@router.get("/recent", response_model=List[QueueItem])
async def get_recent_activity(
    limit: int = 10,
    service: QueueService = Depends(get_service)
):
    """Get recent queue activity."""
    return service.get_recent_activity(limit)


# ============================================================
# Queue Control Endpoints
# ============================================================

@router.post("/pause")
async def pause_queue(
    service: QueueService = Depends(get_service)
):
    """Pause the queue processing."""
    service.pause_queue()
    return {"status": "paused", "message": "Queue processing paused"}


@router.post("/resume")
async def resume_queue(
    service: QueueService = Depends(get_service)
):
    """Resume the queue processing."""
    service.resume_queue()
    return {"status": "resumed", "message": "Queue processing resumed"}


@router.delete("/{item_id}")
async def cancel_queue_item(
    item_id: str,
    service: QueueService = Depends(get_service)
):
    """Cancel a queued or scheduled item."""
    success = service.cancel_item(item_id)
    
    if success:
        return {"status": "cancelled", "item_id": item_id}
    else:
        raise HTTPException(
            status_code=404, 
            detail="Item not found or cannot be cancelled"
        )


# ============================================================
# Demo/Testing Endpoints
# ============================================================

@router.post("/simulate/send/{item_id}")
async def simulate_send(
    item_id: str,
    service: QueueService = Depends(get_service)
):
    """
    Simulate sending a connection (for demo/testing).
    Marks the item as sent.
    """
    success = service.mark_as_sent(item_id)
    
    if success:
        return {"status": "sent", "item_id": item_id}
    else:
        raise HTTPException(status_code=404, detail="Item not found")


@router.post("/simulate/accept/{item_id}")
async def simulate_accept(
    item_id: str,
    service: QueueService = Depends(get_service)
):
    """
    Simulate a connection being accepted (for demo/testing).
    """
    success = service.mark_as_accepted(item_id)
    
    if success:
        return {"status": "accepted", "item_id": item_id}
    else:
        raise HTTPException(status_code=404, detail="Item not found")


@router.post("/demo/populate")
async def populate_demo_data(
    count: int = 25,
    service: QueueService = Depends(get_service)
):
    """
    Populate queue with demo data for testing.
    Creates sample contacts with varying priorities.
    """
    import random
    
    demo_contacts = [
        ("Sarah Chen", "CEO", "TechVentures Inc", 95),
        ("Michael Rodriguez", "CTO", "InnovateTech", 92),
        ("Emily Johnson", "VP Engineering", "DataFlow Systems", 85),
        ("David Kim", "Director of Product", "AI Solutions", 75),
        ("Jessica Martinez", "Head of Sales", "GrowthFirst", 78),
        ("Chris Thompson", "Senior Manager", "CloudScale", 65),
        ("Amanda Lee", "Product Manager", "StartupHub", 60),
        ("Robert Wilson", "Software Engineer", "CodeCraft", 45),
        ("Michelle Brown", "Data Analyst", "InsightCo", 40),
        ("James Taylor", "Marketing Lead", "BrandBoost", 55),
        ("Lisa Anderson", "HR Director", "TalentPro", 70),
        ("Kevin Martin", "CFO", "FinanceFirst", 90),
        ("Rachel White", "Founder", "NewVenture", 88),
        ("Daniel Garcia", "VP Sales", "SalesForce Pro", 82),
        ("Nicole Harris", "Technical Lead", "DevOps Inc", 58),
    ]
    
    contacts = []
    for i in range(min(count, 50)):
        name, title, company, base_score = demo_contacts[i % len(demo_contacts)]
        
        # Add some variation
        score = base_score + random.randint(-5, 5)
        score = max(20, min(100, score))
        
        contacts.append(QueueItemBase(
            contact_name=f"{name}" if i < len(demo_contacts) else f"{name} #{i}",
            contact_title=title,
            contact_company=company,
            priority_score=score,
            connection_note=f"Hi {name.split()[0]}, I saw we both attended the Tech Summit 2024. Would love to connect and share insights!",
            event_name="Tech Summit 2024"
        ))
    
    result = service.add_to_queue(contacts, "Tech Summit 2024")
    
    return {
        "message": f"Added {result.added} demo contacts",
        "scheduled": result.scheduled,
        "estimated_days": result.estimated_completion_days
    }

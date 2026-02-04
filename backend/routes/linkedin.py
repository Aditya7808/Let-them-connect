"""
Invite Automator Backend - LinkedIn API Routes
Handles LinkedIn profile matching and automation endpoints.
"""

import logging
from typing import List, Optional

from fastapi import APIRouter, HTTPException, BackgroundTasks
from pydantic import BaseModel, Field

from services.linkedin_matcher import get_profile_matcher, ProfileMatch
from services.linkedin_automation import (
    get_linkedin_automation, 
    LinkedInCredentials,
    ConnectionStatus,
    ConnectionResult,
    PLAYWRIGHT_AVAILABLE
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/linkedin", tags=["linkedin"])


# ============================================================
# Request/Response Models
# ============================================================

class ProfileSearchRequest(BaseModel):
    """Request to search for a LinkedIn profile."""
    name: str = Field(..., description="Full name of the contact")
    title: Optional[str] = Field(None, description="Job title")
    company: Optional[str] = Field(None, description="Company name")
    location: Optional[str] = Field(None, description="Location")


class ProfileSearchResponse(BaseModel):
    """Response from profile search."""
    found: bool
    linkedin_url: Optional[str] = None
    confidence: float = 0.0
    profile_name: Optional[str] = None
    profile_headline: Optional[str] = None
    name_match: bool = False
    title_match: bool = False
    company_match: bool = False


class BatchSearchRequest(BaseModel):
    """Request to search for multiple profiles."""
    contacts: List[ProfileSearchRequest]


class BatchSearchResponse(BaseModel):
    """Response from batch profile search."""
    total: int
    found: int
    not_found: int
    results: List[ProfileSearchResponse]


class LoginRequest(BaseModel):
    """LinkedIn login credentials."""
    email: str = Field(..., description="LinkedIn email")
    password: str = Field(..., description="LinkedIn password")


class ConnectionRequest(BaseModel):
    """Request to send a connection."""
    linkedin_url: str = Field(..., description="LinkedIn profile URL")
    note: Optional[str] = Field(None, description="Personalized connection note")


class ConnectionResponse(BaseModel):
    """Response from connection request."""
    status: str
    linkedin_url: str
    message: str


class AutomationStatusResponse(BaseModel):
    """Status of the automation system."""
    playwright_available: bool
    logged_in: bool
    browser_running: bool


# ============================================================
# Profile Matching Endpoints
# ============================================================

@router.post("/search", response_model=ProfileSearchResponse)
async def search_profile(request: ProfileSearchRequest):
    """
    Search for a LinkedIn profile by name, title, and company.
    
    Uses search engines to find the most likely profile match.
    Returns a confidence score based on how well the result matches.
    """
    matcher = get_profile_matcher()
    
    try:
        result = await matcher.find_profile(
            name=request.name,
            title=request.title,
            company=request.company,
            location=request.location
        )
        
        if result:
            return ProfileSearchResponse(
                found=True,
                linkedin_url=result.linkedin_url,
                confidence=result.confidence,
                profile_name=result.profile_name,
                profile_headline=result.profile_headline,
                name_match=result.name_match,
                title_match=result.title_match,
                company_match=result.company_match
            )
        
        return ProfileSearchResponse(found=False)
        
    except Exception as e:
        logger.error(f"Profile search error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/search/batch", response_model=BatchSearchResponse)
async def search_profiles_batch(request: BatchSearchRequest):
    """
    Search for multiple LinkedIn profiles.
    
    Note: This may take a while due to rate limiting.
    Consider using background tasks for large batches.
    """
    matcher = get_profile_matcher()
    
    if len(request.contacts) > 50:
        raise HTTPException(
            status_code=400, 
            detail="Maximum 50 contacts per batch. Use background jobs for larger batches."
        )
    
    try:
        contacts_data = [
            {
                'name': c.name,
                'title': c.title,
                'company': c.company,
                'location': c.location
            }
            for c in request.contacts
        ]
        
        results = await matcher.find_profiles_batch(contacts_data)
        
        search_results = []
        found_count = 0
        
        for contact, match in results:
            if match:
                found_count += 1
                search_results.append(ProfileSearchResponse(
                    found=True,
                    linkedin_url=match.linkedin_url,
                    confidence=match.confidence,
                    profile_name=match.profile_name,
                    profile_headline=match.profile_headline,
                    name_match=match.name_match,
                    title_match=match.title_match,
                    company_match=match.company_match
                ))
            else:
                search_results.append(ProfileSearchResponse(
                    found=False,
                    profile_name=contact.get('name', '')
                ))
        
        return BatchSearchResponse(
            total=len(request.contacts),
            found=found_count,
            not_found=len(request.contacts) - found_count,
            results=search_results
        )
        
    except Exception as e:
        logger.error(f"Batch search error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# ============================================================
# Automation Endpoints
# ============================================================

@router.get("/automation/status", response_model=AutomationStatusResponse)
async def get_automation_status():
    """
    Get the status of the LinkedIn automation system.
    
    Returns whether Playwright is available and if we're logged in.
    """
    if not PLAYWRIGHT_AVAILABLE:
        return AutomationStatusResponse(
            playwright_available=False,
            logged_in=False,
            browser_running=False
        )
    
    automation = get_linkedin_automation()
    
    return AutomationStatusResponse(
        playwright_available=True,
        logged_in=automation._logged_in if automation else False,
        browser_running=automation.browser is not None if automation else False
    )


@router.post("/automation/login")
async def login_to_linkedin(request: LoginRequest):
    """
    Log in to LinkedIn for automation.
    
    Saves session cookies for future use.
    
    WARNING: Use with caution. LinkedIn may detect automation
    and restrict your account.
    """
    if not PLAYWRIGHT_AVAILABLE:
        raise HTTPException(
            status_code=503, 
            detail="Playwright not installed. Run: pip install playwright && playwright install chromium"
        )
    
    automation = get_linkedin_automation(headless=False)  # Show browser for login
    
    try:
        await automation.start()
        
        credentials = LinkedInCredentials(
            email=request.email,
            password=request.password
        )
        
        success = await automation.login(credentials)
        
        if success:
            return {"status": "success", "message": "Logged in to LinkedIn successfully"}
        else:
            raise HTTPException(
                status_code=401, 
                detail="Login failed. Check credentials or handle security challenge manually."
            )
    
    except Exception as e:
        logger.error(f"Login error: {e}")
        raise HTTPException(status_code=500, detail=str(e))
    
    finally:
        # Keep browser running for further operations
        pass


@router.post("/automation/connect", response_model=ConnectionResponse)
async def send_connection(request: ConnectionRequest):
    """
    Send a LinkedIn connection request.
    
    Requires prior login. Use with appropriate delays between requests.
    """
    if not PLAYWRIGHT_AVAILABLE:
        raise HTTPException(
            status_code=503, 
            detail="Playwright not installed"
        )
    
    automation = get_linkedin_automation()
    
    if not automation._logged_in:
        raise HTTPException(
            status_code=401, 
            detail="Not logged in. Call /automation/login first."
        )
    
    try:
        result = await automation.send_connection_request(
            linkedin_url=request.linkedin_url,
            note=request.note
        )
        
        return ConnectionResponse(
            status=result.status.value,
            linkedin_url=result.linkedin_url,
            message=result.message
        )
        
    except Exception as e:
        logger.error(f"Connection error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/automation/stop")
async def stop_automation():
    """
    Stop the browser and save session.
    """
    if not PLAYWRIGHT_AVAILABLE:
        return {"status": "ok", "message": "Playwright not running"}
    
    automation = get_linkedin_automation()
    
    try:
        await automation.stop()
        return {"status": "success", "message": "Browser stopped and session saved"}
    except Exception as e:
        logger.error(f"Stop error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# ============================================================
# Queue Integration Endpoints
# ============================================================

@router.post("/enrich-queue")
async def enrich_queue_with_linkedin_urls(background_tasks: BackgroundTasks):
    """
    Background task to find LinkedIn URLs for queued contacts.
    
    Searches for profiles for all contacts in the queue that don't have LinkedIn URLs.
    """
    from services.queue import get_queue_service, SessionLocal, QueueItemDB
    
    async def enrich_task():
        matcher = get_profile_matcher()
        db = SessionLocal()
        
        try:
            # Get contacts without LinkedIn URLs
            contacts = db.query(QueueItemDB).filter(
                QueueItemDB.linkedin_url.is_(None)
            ).all()
            
            enriched = 0
            for contact in contacts:
                result = await matcher.find_profile(
                    name=contact.contact_name,
                    title=contact.contact_title,
                    company=contact.contact_company
                )
                
                if result and result.confidence >= 0.5:
                    contact.linkedin_url = result.linkedin_url
                    enriched += 1
                    db.commit()
            
            logger.info(f"Enriched {enriched}/{len(contacts)} contacts with LinkedIn URLs")
            
        finally:
            db.close()
    
    background_tasks.add_task(lambda: asyncio.run(enrich_task()))
    
    return {"status": "started", "message": "LinkedIn URL enrichment started in background"}


import asyncio

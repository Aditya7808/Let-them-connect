"""
Invite Automator Backend - Scoring API Routes
Handles priority scoring configuration and execution.
"""

import logging
from typing import List, Optional

from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel, Field

from models import ExtractedContact, ScoredContact
from services import get_scoring_service, PriorityScoringService, ScoringConfig, ScoringRule

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/scoring", tags=["scoring"])


# ============================================================
# Request/Response Models
# ============================================================

class ScoringRuleRequest(BaseModel):
    """API model for a scoring rule."""
    name: str = Field(..., description="Rule name")
    patterns: List[str] = Field(..., description="Patterns to match")
    score_adjustment: int = Field(..., description="Score adjustment (-100 to 100)")
    field: str = Field(default="title", description="Field to match: title, company, name")
    is_negative: bool = Field(default=False, description="Whether this is a negative rule")
    priority: int = Field(default=0, description="Rule priority (higher = applies first)")


class ScoringConfigRequest(BaseModel):
    """API model for scoring configuration."""
    priority_title_keywords: List[str] = Field(
        default_factory=list,
        description="Keywords in titles to prioritize (e.g., 'CEO', 'VP')"
    )
    target_companies: List[str] = Field(
        default_factory=list,
        description="Target companies to prioritize"
    )
    negative_keywords: List[str] = Field(
        default_factory=list,
        description="Keywords to deprioritize (e.g., 'intern', 'student')"
    )
    custom_rules: List[ScoringRuleRequest] = Field(
        default_factory=list,
        description="Custom scoring rules"
    )
    title_weight: float = Field(default=0.5, ge=0, le=1, description="Weight for title scoring")
    company_weight: float = Field(default=0.25, ge=0, le=1, description="Weight for company scoring")
    data_quality_weight: float = Field(default=0.15, ge=0, le=1, description="Weight for data quality")
    custom_rules_weight: float = Field(default=0.10, ge=0, le=1, description="Weight for custom rules")


class ScoreContactsRequest(BaseModel):
    """Request to score a list of contacts."""
    contacts: List[ExtractedContact]
    config: Optional[ScoringConfigRequest] = None


class ScoreContactsResponse(BaseModel):
    """Response with scored contacts."""
    contacts: List[ScoredContact]
    total_scored: int
    score_distribution: dict
    top_contacts: List[dict]


class ScoreBreakdownResponse(BaseModel):
    """Detailed score breakdown for a contact."""
    name: str
    final_score: int
    reasons: List[str]
    title: Optional[str]
    company: Optional[str]
    has_email: bool
    has_linkedin: bool
    confidence: str


# ============================================================
# Helper Functions
# ============================================================

def convert_config(config_request: Optional[ScoringConfigRequest]) -> Optional[ScoringConfig]:
    """Convert API config model to service config."""
    if not config_request:
        return None
    
    custom_rules = [
        ScoringRule(
            name=rule.name,
            patterns=rule.patterns,
            score_adjustment=rule.score_adjustment,
            field=rule.field,
            is_negative=rule.is_negative,
            priority=rule.priority
        )
        for rule in config_request.custom_rules
    ]
    
    return ScoringConfig(
        priority_title_keywords=config_request.priority_title_keywords,
        target_companies=config_request.target_companies,
        negative_keywords=config_request.negative_keywords,
        custom_rules=custom_rules,
        title_weight=config_request.title_weight,
        company_weight=config_request.company_weight,
        data_quality_weight=config_request.data_quality_weight,
        custom_rules_weight=config_request.custom_rules_weight
    )


def calculate_distribution(contacts: List[ScoredContact]) -> dict:
    """Calculate score distribution statistics."""
    if not contacts:
        return {"high": 0, "medium": 0, "low": 0}
    
    scores = [c.priority_score for c in contacts]
    
    return {
        "high": sum(1 for s in scores if s >= 70),
        "medium": sum(1 for s in scores if 40 <= s < 70),
        "low": sum(1 for s in scores if s < 40),
        "average": sum(scores) / len(scores),
        "highest": max(scores),
        "lowest": min(scores)
    }


# ============================================================
# API Endpoints
# ============================================================

@router.post("/score", response_model=ScoreContactsResponse)
async def score_contacts(request: ScoreContactsRequest):
    """
    Score a list of contacts based on priority rules.
    Returns contacts sorted by priority with detailed reasoning.
    """
    if not request.contacts:
        raise HTTPException(status_code=400, detail="No contacts provided")
    
    # Convert config
    config = convert_config(request.config)
    
    # Get scoring service
    service = get_scoring_service(config)
    
    # Score contacts
    scored_contacts = service.score_contacts(request.contacts, config)
    
    # Calculate distribution
    distribution = calculate_distribution(scored_contacts)
    
    # Get top contacts summary
    top_contacts = [
        {
            "name": c.name,
            "title": c.title,
            "company": c.company,
            "score": c.priority_score,
            "top_reason": c.priority_reasons[0] if c.priority_reasons else None
        }
        for c in scored_contacts[:10]
    ]
    
    logger.info(f"Scored {len(scored_contacts)} contacts")
    
    return ScoreContactsResponse(
        contacts=scored_contacts,
        total_scored=len(scored_contacts),
        score_distribution=distribution,
        top_contacts=top_contacts
    )


@router.post("/score-single", response_model=ScoredContact)
async def score_single_contact(
    contact: ExtractedContact,
    config: Optional[ScoringConfigRequest] = None
):
    """
    Score a single contact and return detailed scoring.
    """
    service_config = convert_config(config)
    service = get_scoring_service(service_config)
    
    scored = service.score_contacts([contact], service_config)
    
    if not scored:
        raise HTTPException(status_code=500, detail="Failed to score contact")
    
    return scored[0]


@router.post("/breakdown", response_model=ScoreBreakdownResponse)
async def get_score_breakdown(
    contact: ExtractedContact,
    config: Optional[ScoringConfigRequest] = None
):
    """
    Get detailed score breakdown for a contact.
    Shows how each factor contributed to the final score.
    """
    service_config = convert_config(config)
    service = get_scoring_service(service_config)
    
    scored = service.score_contacts([contact], service_config)
    
    if not scored:
        raise HTTPException(status_code=500, detail="Failed to score contact")
    
    breakdown = service.get_score_breakdown(scored[0])
    
    return ScoreBreakdownResponse(**breakdown)


@router.get("/title-tiers")
async def get_title_tiers():
    """
    Get the title tier hierarchy used for scoring.
    Useful for understanding how titles are ranked.
    """
    from services.scoring import TitleTier
    
    return {
        "tiers": [
            {
                "name": tier.name,
                "base_score": tier.value,
                "description": _get_tier_description(tier)
            }
            for tier in TitleTier
        ]
    }


@router.get("/default-config")
async def get_default_config():
    """
    Get the default scoring configuration.
    """
    config = ScoringConfig()
    
    return {
        "title_weight": config.title_weight,
        "company_weight": config.company_weight,
        "data_quality_weight": config.data_quality_weight,
        "custom_rules_weight": config.custom_rules_weight,
        "target_company_bonus": config.target_company_bonus,
        "priority_keyword_bonus": config.priority_keyword_bonus,
        "email_bonus": config.email_bonus,
        "linkedin_bonus": config.linkedin_bonus,
        "negative_keyword_penalty": config.negative_keyword_penalty
    }


def _get_tier_description(tier) -> str:
    """Get description for a title tier."""
    descriptions = {
        "C_LEVEL": "C-Suite executives (CEO, CTO, CFO, etc.)",
        "FOUNDER": "Founders and Co-founders",
        "VP": "Vice Presidents (VP, SVP, EVP)",
        "DIRECTOR": "Directors and Heads of departments",
        "SENIOR_MANAGER": "Senior Managers and Principals",
        "MANAGER": "Managers and Team Leads",
        "SENIOR_IC": "Senior Individual Contributors",
        "MID_IC": "Mid-level Individual Contributors",
        "JUNIOR": "Junior-level and Entry-level roles",
        "UNKNOWN": "Unrecognized or missing title"
    }
    return descriptions.get(tier.name, "")

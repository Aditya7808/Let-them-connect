"""
Invite Automator Backend - Priority Scoring Service
Intelligent contact prioritization based on configurable rules and AI.
"""

import re
import logging
from typing import List, Dict, Optional, Tuple
from dataclasses import dataclass, field
from enum import Enum

from models import ExtractedContact, ScoredContact, ExtractionConfidence

logger = logging.getLogger(__name__)


class TitleTier(Enum):
    """Job title hierarchy tiers with base scores."""
    C_LEVEL = 95          # CEO, CTO, CFO, COO, CMO, CIO
    FOUNDER = 90          # Founder, Co-founder
    VP = 80               # Vice President, SVP, EVP
    DIRECTOR = 70         # Director, Head of
    SENIOR_MANAGER = 60   # Senior Manager, Principal
    MANAGER = 50          # Manager, Lead
    SENIOR_IC = 40        # Senior Engineer, Senior Analyst
    MID_IC = 30           # Engineer, Analyst, Specialist
    JUNIOR = 20           # Junior, Associate, Intern
    UNKNOWN = 25          # No title or unrecognized


@dataclass
class ScoringRule:
    """A scoring rule with pattern matching and score adjustment."""
    name: str
    patterns: List[str]
    score_adjustment: int
    field: str = "title"  # Which field to match: title, company, name
    is_negative: bool = False
    priority: int = 0  # Higher priority rules apply first


@dataclass
class ScoringConfig:
    """Configuration for the scoring engine."""
    # User-defined priority keywords for titles
    priority_title_keywords: List[str] = field(default_factory=list)
    
    # User-defined target companies
    target_companies: List[str] = field(default_factory=list)
    
    # User-defined negative keywords (to deprioritize)
    negative_keywords: List[str] = field(default_factory=list)
    
    # Custom scoring rules
    custom_rules: List[ScoringRule] = field(default_factory=list)
    
    # Weights for different scoring factors (0-1)
    title_weight: float = 0.5
    company_weight: float = 0.25
    data_quality_weight: float = 0.15
    custom_rules_weight: float = 0.10
    
    # Bonus points
    target_company_bonus: int = 20
    priority_keyword_bonus: int = 15
    email_bonus: int = 5
    linkedin_bonus: int = 10
    
    # Penalties
    negative_keyword_penalty: int = -20


class PriorityScoringService:
    """
    Professional priority scoring service for contact ranking.
    
    Features:
    - Title hierarchy scoring
    - Company-based scoring
    - User-defined rules
    - Data quality scoring
    - Detailed score explanations
    """
    
    # Comprehensive title patterns organized by tier
    TITLE_PATTERNS: Dict[TitleTier, List[str]] = {
        TitleTier.C_LEVEL: [
            r'\bceo\b', r'\bchief executive officer\b',
            r'\bcto\b', r'\bchief technology officer\b', r'\bchief technical officer\b',
            r'\bcfo\b', r'\bchief financial officer\b',
            r'\bcoo\b', r'\bchief operating officer\b',
            r'\bcmo\b', r'\bchief marketing officer\b',
            r'\bcio\b', r'\bchief information officer\b',
            r'\bcso\b', r'\bchief security officer\b', r'\bchief strategy officer\b',
            r'\bcpo\b', r'\bchief product officer\b', r'\bchief people officer\b',
            r'\bcro\b', r'\bchief revenue officer\b',
            r'\bchief\s+\w+\s+officer\b',
            r'\bc-suite\b', r'\bc suite\b',
        ],
        TitleTier.FOUNDER: [
            r'\bfounder\b', r'\bco-founder\b', r'\bcofounder\b',
            r'\bfounding\s+\w+\b',
            r'\bowner\b', r'\bproprietor\b',
            r'\bpartner\b(?!.*associate)',  # Partner but not Associate Partner
            r'\bgeneral partner\b', r'\bmanaging partner\b',
        ],
        TitleTier.VP: [
            r'\bvice president\b', r'\bvp\b',
            r'\bsvp\b', r'\bsenior vice president\b',
            r'\bevp\b', r'\bexecutive vice president\b',
            r'\bavp\b', r'\bassistant vice president\b',
            r'\bgvp\b', r'\bgroup vice president\b',
        ],
        TitleTier.DIRECTOR: [
            r'\bdirector\b(?!.*associate)',
            r'\bhead of\b',
            r'\bglobal head\b',
            r'\bregional head\b',
            r'\bgeneral manager\b', r'\bgm\b',
            r'\bcountry manager\b',
            r'\bmanaging director\b', r'\bmd\b',
        ],
        TitleTier.SENIOR_MANAGER: [
            r'\bsenior manager\b',
            r'\bprincipal\b',
            r'\bgroup manager\b',
            r'\bprogram manager\b',
            r'\bportfolio manager\b',
        ],
        TitleTier.MANAGER: [
            r'\bmanager\b',
            r'\blead\b',
            r'\bteam lead\b',
            r'\btech lead\b',
            r'\bsupervisor\b',
            r'\bcoordinator\b(?!.*intern)',
        ],
        TitleTier.SENIOR_IC: [
            r'\bsenior\s+\w+\b',
            r'\bsr\.\s*\w+\b',
            r'\bstaff\s+\w+\b',
            r'\bprincipal\s+engineer\b',
            r'\barchitect\b',
        ],
        TitleTier.MID_IC: [
            r'\bengineer\b(?!.*intern)',
            r'\bdeveloper\b(?!.*intern)',
            r'\bdesigner\b(?!.*intern)',
            r'\banalyst\b(?!.*intern)',
            r'\bspecialist\b',
            r'\bconsultant\b',
            r'\badvisor\b',
        ],
        TitleTier.JUNIOR: [
            r'\bjunior\b', r'\bjr\.\b',
            r'\bentry level\b', r'\bentry-level\b',
            r'\bassociate\b(?!.*director|.*partner|.*vp)',
            r'\bintern\b', r'\binternship\b',
            r'\btrainee\b',
            r'\bgraduate\b',
            r'\bstudent\b',
        ],
    }
    
    # Enterprise company patterns (large, well-known companies)
    ENTERPRISE_COMPANIES = [
        'google', 'microsoft', 'apple', 'amazon', 'meta', 'facebook',
        'netflix', 'salesforce', 'oracle', 'ibm', 'intel', 'cisco',
        'adobe', 'nvidia', 'paypal', 'uber', 'airbnb', 'stripe',
        'mckinsey', 'bcg', 'bain', 'deloitte', 'kpmg', 'pwc', 'ey',
        'goldman sachs', 'jp morgan', 'morgan stanley', 'blackrock',
        'accenture', 'capgemini', 'infosys', 'tcs', 'wipro',
    ]
    
    def __init__(self, config: Optional[ScoringConfig] = None):
        """Initialize scoring service with optional configuration."""
        self.config = config or ScoringConfig()
        self._compile_patterns()
    
    def _compile_patterns(self):
        """Pre-compile regex patterns for performance."""
        self._compiled_title_patterns: Dict[TitleTier, List[re.Pattern]] = {}
        
        for tier, patterns in self.TITLE_PATTERNS.items():
            self._compiled_title_patterns[tier] = [
                re.compile(pattern, re.IGNORECASE) 
                for pattern in patterns
            ]
        
        # Compile enterprise company patterns
        self._enterprise_pattern = re.compile(
            r'\b(' + '|'.join(self.ENTERPRISE_COMPANIES) + r')\b',
            re.IGNORECASE
        )
    
    def score_contacts(
        self, 
        contacts: List[ExtractedContact],
        config: Optional[ScoringConfig] = None
    ) -> List[ScoredContact]:
        """
        Score a list of contacts and return them sorted by priority.
        
        Args:
            contacts: List of extracted contacts to score
            config: Optional scoring configuration (uses default if not provided)
        
        Returns:
            List of scored contacts, sorted by priority (highest first)
        """
        if config:
            self.config = config
            self._compile_patterns()
        
        scored_contacts = []
        
        for contact in contacts:
            scored = self._score_contact(contact)
            scored_contacts.append(scored)
        
        # Sort by priority (highest first)
        scored_contacts.sort(key=lambda c: c.priority_score, reverse=True)
        
        logger.info(f"Scored {len(scored_contacts)} contacts")
        
        return scored_contacts
    
    def _score_contact(self, contact: ExtractedContact) -> ScoredContact:
        """Score a single contact with detailed reasoning."""
        reasons: List[str] = []
        
        # 1. Title-based scoring
        title_score, title_reason = self._score_title(contact.title)
        if title_reason:
            reasons.append(title_reason)
        
        # 2. Company-based scoring
        company_score, company_reasons = self._score_company(contact.company)
        reasons.extend(company_reasons)
        
        # 3. Data quality scoring
        quality_score, quality_reasons = self._score_data_quality(contact)
        reasons.extend(quality_reasons)
        
        # 4. Custom rules scoring
        custom_score, custom_reasons = self._apply_custom_rules(contact)
        reasons.extend(custom_reasons)
        
        # Calculate weighted final score
        final_score = (
            title_score * self.config.title_weight +
            company_score * self.config.company_weight +
            quality_score * self.config.data_quality_weight +
            custom_score * self.config.custom_rules_weight
        )
        
        # Apply bonuses and penalties
        bonus_penalty, bonus_reasons = self._apply_bonuses_penalties(contact)
        reasons.extend(bonus_reasons)
        final_score += bonus_penalty
        
        # Clamp score to 0-100
        final_score = max(0, min(100, int(final_score)))
        
        return ScoredContact(
            name=contact.name,
            title=contact.title,
            company=contact.company,
            email=contact.email,
            linkedin_url=contact.linkedin_url,
            confidence=contact.confidence,
            raw_text=contact.raw_text,
            row_number=contact.row_number,
            priority_score=final_score,
            priority_reasons=reasons
        )
    
    def _score_title(self, title: Optional[str]) -> Tuple[int, Optional[str]]:
        """Score based on job title hierarchy."""
        if not title:
            return TitleTier.UNKNOWN.value, None
        
        title_lower = title.lower()
        
        # Check each tier from highest to lowest
        for tier in TitleTier:
            if tier == TitleTier.UNKNOWN:
                continue
            
            patterns = self._compiled_title_patterns.get(tier, [])
            for pattern in patterns:
                if pattern.search(title_lower):
                    return tier.value, f"{tier.name.replace('_', ' ').title()} title detected"
        
        return TitleTier.UNKNOWN.value, None
    
    def _score_company(self, company: Optional[str]) -> Tuple[int, List[str]]:
        """Score based on company characteristics."""
        if not company:
            return 50, []  # Neutral score
        
        reasons = []
        score = 50  # Base score
        company_lower = company.lower()
        
        # Check if it's a target company
        if self.config.target_companies:
            for target in self.config.target_companies:
                if target.lower() in company_lower:
                    score += self.config.target_company_bonus
                    reasons.append(f"Target company: {target}")
                    break
        
        # Check if it's an enterprise company
        if self._enterprise_pattern.search(company_lower):
            score += 15
            reasons.append("Enterprise company")
        
        # Look for company type indicators
        if any(kw in company_lower for kw in ['inc', 'corp', 'ltd', 'llc', 'plc']):
            score += 5  # Established company
        
        if any(kw in company_lower for kw in ['ventures', 'capital', 'partners', 'investment']):
            score += 10
            reasons.append("Investment/VC firm")
        
        return min(100, score), reasons
    
    def _score_data_quality(self, contact: ExtractedContact) -> Tuple[int, List[str]]:
        """Score based on data completeness and quality."""
        reasons = []
        score = 50  # Base score
        
        # Name quality
        if contact.name and len(contact.name.split()) >= 2:
            score += 10
        
        # Has title
        if contact.title:
            score += 15
            reasons.append("Has job title")
        
        # Has company
        if contact.company:
            score += 10
            reasons.append("Has company info")
        
        # Has email
        if contact.email:
            score += self.config.email_bonus
            reasons.append("Has email")
        
        # Has LinkedIn
        if contact.linkedin_url:
            score += self.config.linkedin_bonus
            reasons.append("Has LinkedIn URL")
        
        # Confidence level adjustment
        if contact.confidence == ExtractionConfidence.HIGH:
            score += 10
        elif contact.confidence == ExtractionConfidence.LOW:
            score -= 10
        
        return min(100, score), reasons
    
    def _apply_custom_rules(self, contact: ExtractedContact) -> Tuple[int, List[str]]:
        """Apply user-defined custom scoring rules."""
        if not self.config.custom_rules:
            return 50, []  # Neutral
        
        reasons = []
        score = 50
        
        # Sort rules by priority
        sorted_rules = sorted(
            self.config.custom_rules, 
            key=lambda r: r.priority, 
            reverse=True
        )
        
        for rule in sorted_rules:
            # Get the field value to match
            if rule.field == "title":
                value = contact.title or ""
            elif rule.field == "company":
                value = contact.company or ""
            elif rule.field == "name":
                value = contact.name or ""
            else:
                continue
            
            value_lower = value.lower()
            
            # Check if any pattern matches
            for pattern in rule.patterns:
                if pattern.lower() in value_lower:
                    score += rule.score_adjustment
                    prefix = "-" if rule.is_negative else "+"
                    reasons.append(f"Rule '{rule.name}': {prefix}{abs(rule.score_adjustment)}")
                    break
        
        return max(0, min(100, score)), reasons
    
    def _apply_bonuses_penalties(self, contact: ExtractedContact) -> Tuple[int, List[str]]:
        """Apply final bonuses and penalties based on configuration."""
        adjustment = 0
        reasons = []
        
        # Priority keyword bonus
        if self.config.priority_title_keywords and contact.title:
            title_lower = contact.title.lower()
            for keyword in self.config.priority_title_keywords:
                if keyword.lower() in title_lower:
                    adjustment += self.config.priority_keyword_bonus
                    reasons.append(f"Priority keyword: {keyword}")
                    break
        
        # Negative keyword penalty
        if self.config.negative_keywords:
            text_to_check = f"{contact.title or ''} {contact.company or ''}".lower()
            for keyword in self.config.negative_keywords:
                if keyword.lower() in text_to_check:
                    adjustment += self.config.negative_keyword_penalty
                    reasons.append(f"Negative keyword: {keyword}")
                    break
        
        return adjustment, reasons
    
    def get_score_breakdown(self, contact: ScoredContact) -> Dict:
        """Get detailed score breakdown for a contact."""
        return {
            "name": contact.name,
            "final_score": contact.priority_score,
            "reasons": contact.priority_reasons,
            "title": contact.title,
            "company": contact.company,
            "has_email": bool(contact.email),
            "has_linkedin": bool(contact.linkedin_url),
            "confidence": contact.confidence.value
        }


# Singleton instance
_scoring_service: Optional[PriorityScoringService] = None


def get_scoring_service(config: Optional[ScoringConfig] = None) -> PriorityScoringService:
    """Get the scoring service singleton."""
    global _scoring_service
    if _scoring_service is None or config:
        _scoring_service = PriorityScoringService(config)
    return _scoring_service

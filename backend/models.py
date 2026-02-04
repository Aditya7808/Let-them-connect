"""
Invite Automator Backend - Data Models
Pydantic models for request/response validation and data structures.
"""

from pydantic import BaseModel, Field, EmailStr, validator
from typing import Optional, List
from enum import Enum
from datetime import datetime


# ============================================================
# Enums
# ============================================================

class ContactStatus(str, Enum):
    """Status of a contact in the connection queue."""
    PENDING = "pending"
    QUEUED = "queued"
    SENT = "sent"
    ACCEPTED = "accepted"
    DECLINED = "declined"
    FAILED = "failed"


class ExtractionConfidence(str, Enum):
    """Confidence level of data extraction."""
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


# ============================================================
# Contact Models
# ============================================================

class ContactBase(BaseModel):
    """Base contact information."""
    name: str = Field(..., min_length=1, max_length=200, description="Full name of the contact")
    title: Optional[str] = Field(None, max_length=200, description="Job title")
    company: Optional[str] = Field(None, max_length=200, description="Company name")
    email: Optional[EmailStr] = Field(None, description="Email address")
    linkedin_url: Optional[str] = Field(None, description="LinkedIn profile URL")


class ExtractedContact(ContactBase):
    """Contact extracted from a document with metadata."""
    confidence: ExtractionConfidence = Field(
        default=ExtractionConfidence.MEDIUM,
        description="Confidence level of extraction accuracy"
    )
    raw_text: Optional[str] = Field(None, description="Original text this contact was extracted from")
    row_number: Optional[int] = Field(None, description="Row number in source document")


class ScoredContact(ExtractedContact):
    """Contact with priority score applied."""
    priority_score: int = Field(
        default=50, 
        ge=0, 
        le=100, 
        description="Priority score from 0-100"
    )
    priority_reasons: List[str] = Field(
        default_factory=list,
        description="Reasons for the assigned priority score"
    )


class QueuedContact(ScoredContact):
    """Contact in the connection queue."""
    id: str = Field(..., description="Unique identifier")
    status: ContactStatus = Field(default=ContactStatus.PENDING)
    scheduled_for: Optional[datetime] = Field(None, description="Scheduled send time")
    sent_at: Optional[datetime] = Field(None, description="Actual send time")
    connection_note: Optional[str] = Field(None, description="Personalized connection note")
    error_message: Optional[str] = Field(None, description="Error message if failed")


# ============================================================
# File Upload Models
# ============================================================

class FileUploadResponse(BaseModel):
    """Response after file upload."""
    filename: str
    file_size: int
    file_type: str
    message: str


# ============================================================
# Parsing Models
# ============================================================

class ColumnMapping(BaseModel):
    """Mapping of CSV columns to contact fields."""
    name_column: Optional[str] = Field(None, description="Column name for full name")
    first_name_column: Optional[str] = Field(None, description="Column for first name")
    last_name_column: Optional[str] = Field(None, description="Column for last name")
    title_column: Optional[str] = Field(None, description="Column for job title")
    company_column: Optional[str] = Field(None, description="Column for company")
    email_column: Optional[str] = Field(None, description="Column for email")
    linkedin_column: Optional[str] = Field(None, description="Column for LinkedIn URL")


class ParseRequest(BaseModel):
    """Request to parse an uploaded file."""
    column_mapping: Optional[ColumnMapping] = Field(
        None, 
        description="Optional column mapping for CSV files"
    )
    use_ai_extraction: bool = Field(
        default=False,
        description="Use AI for intelligent extraction (requires API key)"
    )


class ParseResult(BaseModel):
    """Result of parsing a document."""
    success: bool
    contacts: List[ExtractedContact]
    total_extracted: int
    warnings: List[str] = Field(default_factory=list)
    detected_columns: Optional[List[str]] = Field(None, description="Detected columns in CSV")
    suggested_mapping: Optional[ColumnMapping] = Field(None, description="AI-suggested column mapping")
    processing_time_ms: float


# ============================================================
# Event Models
# ============================================================

class EventBase(BaseModel):
    """Base event information."""
    name: str = Field(..., min_length=1, max_length=200, description="Event name")
    date: Optional[datetime] = Field(None, description="Event date")
    description: Optional[str] = Field(None, description="Event description")


class Event(EventBase):
    """Event with additional metadata."""
    id: str
    created_at: datetime
    contact_count: int = 0


# ============================================================
# API Response Models
# ============================================================

class HealthResponse(BaseModel):
    """Health check response."""
    status: str
    version: str
    timestamp: datetime


class ErrorResponse(BaseModel):
    """Error response model."""
    error: str
    detail: Optional[str] = None
    code: Optional[str] = None

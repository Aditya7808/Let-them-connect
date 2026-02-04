"""
Invite Automator Backend - Parse API Routes
Handles file upload and parsing endpoints.
"""

import uuid
import shutil
import logging
from pathlib import Path
from typing import Optional, List

from fastapi import APIRouter, UploadFile, File, HTTPException, Depends, Form
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from config import Settings, get_settings
from models import (
    ParseResult, 
    ColumnMapping, 
    FileUploadResponse,
    ErrorResponse,
    ScoredContact
)
from services import get_parser_service, ParserService, get_scoring_service, ScoringConfig

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/parse", tags=["parsing"])

# Temporary upload directory
UPLOAD_DIR = Path("uploads")
UPLOAD_DIR.mkdir(exist_ok=True)


def get_parser() -> ParserService:
    """Dependency to get parser service."""
    return get_parser_service()


@router.post(
    "/upload",
    response_model=FileUploadResponse,
    responses={
        400: {"model": ErrorResponse},
        413: {"model": ErrorResponse}
    }
)
async def upload_file(
    file: UploadFile = File(...),
    settings: Settings = Depends(get_settings)
):
    """
    Upload a file for parsing.
    Returns file metadata and a file ID for subsequent operations.
    """
    # Validate file extension
    if not file.filename:
        raise HTTPException(status_code=400, detail="No filename provided")
    
    suffix = Path(file.filename).suffix.lower().lstrip('.')
    if suffix not in settings.allowed_extensions_list:
        raise HTTPException(
            status_code=400, 
            detail=f"Unsupported file type. Allowed: {settings.allowed_extensions}"
        )
    
    # Read file content
    content = await file.read()
    
    # Check file size
    if len(content) > settings.max_file_size_bytes:
        raise HTTPException(
            status_code=413,
            detail=f"File too large. Maximum size is {settings.max_file_size_mb}MB"
        )
    
    if len(content) == 0:
        raise HTTPException(status_code=400, detail="File is empty")
    
    # Generate unique file ID and save
    file_id = str(uuid.uuid4())
    file_path = UPLOAD_DIR / f"{file_id}.{suffix}"
    
    try:
        with open(file_path, "wb") as f:
            f.write(content)
    except Exception as e:
        logger.error(f"Failed to save file: {e}")
        raise HTTPException(status_code=500, detail="Failed to save file")
    
    logger.info(f"Uploaded file: {file.filename} -> {file_id}")
    
    return FileUploadResponse(
        filename=file.filename,
        file_size=len(content),
        file_type=suffix,
        message=f"File uploaded successfully. ID: {file_id}"
    )


@router.post(
    "/extract/{file_id}",
    response_model=ParseResult,
    responses={
        404: {"model": ErrorResponse},
        500: {"model": ErrorResponse}
    }
)
async def extract_contacts(
    file_id: str,
    name_column: Optional[str] = Form(None),
    first_name_column: Optional[str] = Form(None),
    last_name_column: Optional[str] = Form(None),
    title_column: Optional[str] = Form(None),
    company_column: Optional[str] = Form(None),
    email_column: Optional[str] = Form(None),
    linkedin_column: Optional[str] = Form(None),
    use_ai: bool = Form(False),
    parser: ParserService = Depends(get_parser),
    settings: Settings = Depends(get_settings)
):
    """
    Extract contacts from an uploaded file.
    Optionally provide column mapping for CSV/Excel files.
    """
    # Find the uploaded file
    file_path = None
    for ext in settings.allowed_extensions_list:
        candidate = UPLOAD_DIR / f"{file_id}.{ext}"
        if candidate.exists():
            file_path = candidate
            break
    
    if not file_path:
        raise HTTPException(status_code=404, detail="File not found")
    
    # Build column mapping if provided
    column_mapping = None
    if any([name_column, first_name_column, last_name_column, 
            title_column, company_column, email_column, linkedin_column]):
        column_mapping = ColumnMapping(
            name_column=name_column,
            first_name_column=first_name_column,
            last_name_column=last_name_column,
            title_column=title_column,
            company_column=company_column,
            email_column=email_column,
            linkedin_column=linkedin_column
        )
    
    # Parse the file
    result = parser.parse_file(file_path, column_mapping, use_ai)
    
    if not result.success:
        raise HTTPException(
            status_code=500, 
            detail=result.warnings[0] if result.warnings else "Parsing failed"
        )
    
    return result


@router.post(
    "/upload-and-extract",
    response_model=ParseResult,
    responses={
        400: {"model": ErrorResponse},
        413: {"model": ErrorResponse},
        500: {"model": ErrorResponse}
    }
)
async def upload_and_extract(
    file: UploadFile = File(...),
    name_column: Optional[str] = Form(None),
    first_name_column: Optional[str] = Form(None),
    last_name_column: Optional[str] = Form(None),
    title_column: Optional[str] = Form(None),
    company_column: Optional[str] = Form(None),
    email_column: Optional[str] = Form(None),
    linkedin_column: Optional[str] = Form(None),
    use_ai: bool = Form(False),
    parser: ParserService = Depends(get_parser),
    settings: Settings = Depends(get_settings)
):
    """
    Upload and extract contacts in a single request.
    Convenience endpoint that combines upload and extract.
    """
    # Validate file extension
    if not file.filename:
        raise HTTPException(status_code=400, detail="No filename provided")
    
    suffix = Path(file.filename).suffix.lower().lstrip('.')
    if suffix not in settings.allowed_extensions_list:
        raise HTTPException(
            status_code=400, 
            detail=f"Unsupported file type. Allowed: {settings.allowed_extensions}"
        )
    
    # Read file content
    content = await file.read()
    
    # Check file size
    if len(content) > settings.max_file_size_bytes:
        raise HTTPException(
            status_code=413,
            detail=f"File too large. Maximum size is {settings.max_file_size_mb}MB"
        )
    
    if len(content) == 0:
        raise HTTPException(status_code=400, detail="File is empty")
    
    # Save temporarily
    file_id = str(uuid.uuid4())
    file_path = UPLOAD_DIR / f"{file_id}.{suffix}"
    
    try:
        with open(file_path, "wb") as f:
            f.write(content)
        
        # Build column mapping if provided
        column_mapping = None
        if any([name_column, first_name_column, last_name_column, 
                title_column, company_column, email_column, linkedin_column]):
            column_mapping = ColumnMapping(
                name_column=name_column,
                first_name_column=first_name_column,
                last_name_column=last_name_column,
                title_column=title_column,
                company_column=company_column,
                email_column=email_column,
                linkedin_column=linkedin_column
            )
        
        # Parse the file
        result = parser.parse_file(file_path, column_mapping, use_ai)
        
        if not result.success:
            raise HTTPException(
                status_code=500, 
                detail=result.warnings[0] if result.warnings else "Parsing failed"
            )
        
        return result
    
    finally:
        # Clean up temporary file
        try:
            file_path.unlink()
        except:
            pass


@router.get(
    "/preview/{file_id}",
    responses={
        404: {"model": ErrorResponse}
    }
)
async def preview_file(
    file_id: str,
    rows: int = 5,
    parser: ParserService = Depends(get_parser),
    settings: Settings = Depends(get_settings)
):
    """
    Get a preview of CSV/Excel file for column mapping.
    Returns column names and first few rows of data.
    """
    # Find the uploaded file
    file_path = None
    for ext in ['csv', 'xlsx', 'xls']:
        candidate = UPLOAD_DIR / f"{file_id}.{ext}"
        if candidate.exists():
            file_path = candidate
            break
    
    if not file_path:
        raise HTTPException(status_code=404, detail="File not found or not a spreadsheet")
    
    columns, data = parser.get_file_preview(file_path, rows)
    
    return {
        "columns": columns,
        "data": data,
        "suggested_mapping": parser.csv_parser.suggested_mapping
    }


@router.delete("/cleanup/{file_id}")
async def cleanup_file(
    file_id: str,
    settings: Settings = Depends(get_settings)
):
    """Delete an uploaded file."""
    deleted = False
    
    for ext in settings.allowed_extensions_list:
        file_path = UPLOAD_DIR / f"{file_id}.{ext}"
        if file_path.exists():
            file_path.unlink()
            deleted = True
            break
    
    if deleted:
        return {"message": "File deleted"}
    else:
        raise HTTPException(status_code=404, detail="File not found")


# ============================================================
# Combined Parse and Score Endpoint
# ============================================================

class ParseAndScoreRequest(BaseModel):
    """Request model for combined parse and score."""
    priority_keywords: List[str] = Field(
        default_factory=list,
        description="Keywords in titles to prioritize (e.g., 'CEO', 'VP')"
    )
    target_companies: List[str] = Field(
        default_factory=list,
        description="Target companies to prioritize"
    )
    negative_keywords: List[str] = Field(
        default_factory=list,
        description="Keywords to deprioritize"
    )


class ParseAndScoreResponse(BaseModel):
    """Response from parse and score endpoint."""
    success: bool
    contacts: List[ScoredContact]
    total_extracted: int
    score_distribution: dict
    warnings: List[str]
    processing_time_ms: float


@router.post(
    "/upload-extract-score",
    response_model=ParseAndScoreResponse,
    responses={
        400: {"model": ErrorResponse},
        413: {"model": ErrorResponse},
        500: {"model": ErrorResponse}
    }
)
async def upload_extract_and_score(
    file: UploadFile = File(...),
    priority_keywords: str = Form(""),  # Comma-separated
    target_companies: str = Form(""),   # Comma-separated
    negative_keywords: str = Form(""),  # Comma-separated
    parser: ParserService = Depends(get_parser),
    settings: Settings = Depends(get_settings)
):
    """
    Upload, extract, and score contacts in a single request.
    This is the main endpoint for full pipeline processing.
    
    Pass comma-separated values for:
    - priority_keywords: Title keywords to prioritize (e.g., "CEO,CTO,VP")
    - target_companies: Companies to prioritize (e.g., "Google,Microsoft")
    - negative_keywords: Keywords to deprioritize (e.g., "intern,student")
    """
    import time
    start_time = time.time()
    
    # Validate file extension
    if not file.filename:
        raise HTTPException(status_code=400, detail="No filename provided")
    
    suffix = Path(file.filename).suffix.lower().lstrip('.')
    if suffix not in settings.allowed_extensions_list:
        raise HTTPException(
            status_code=400, 
            detail=f"Unsupported file type. Allowed: {settings.allowed_extensions}"
        )
    
    # Read file content
    content = await file.read()
    
    # Check file size
    if len(content) > settings.max_file_size_bytes:
        raise HTTPException(
            status_code=413,
            detail=f"File too large. Maximum size is {settings.max_file_size_mb}MB"
        )
    
    if len(content) == 0:
        raise HTTPException(status_code=400, detail="File is empty")
    
    # Save temporarily
    file_id = str(uuid.uuid4())
    file_path = UPLOAD_DIR / f"{file_id}.{suffix}"
    
    try:
        with open(file_path, "wb") as f:
            f.write(content)
        
        # Step 1: Parse the file
        parse_result = parser.parse_file(file_path)
        
        if not parse_result.success:
            raise HTTPException(
                status_code=500, 
                detail=parse_result.warnings[0] if parse_result.warnings else "Parsing failed"
            )
        
        # Step 2: Configure and run scoring
        # Parse comma-separated values
        priority_list = [k.strip() for k in priority_keywords.split(",") if k.strip()]
        companies_list = [c.strip() for c in target_companies.split(",") if c.strip()]
        negative_list = [n.strip() for n in negative_keywords.split(",") if n.strip()]
        
        scoring_config = ScoringConfig(
            priority_title_keywords=priority_list,
            target_companies=companies_list,
            negative_keywords=negative_list
        )
        
        scoring_service = get_scoring_service(scoring_config)
        scored_contacts = scoring_service.score_contacts(parse_result.contacts, scoring_config)
        
        # Calculate distribution
        scores = [c.priority_score for c in scored_contacts]
        distribution = {
            "high": sum(1 for s in scores if s >= 70),
            "medium": sum(1 for s in scores if 40 <= s < 70),
            "low": sum(1 for s in scores if s < 40),
            "average": round(sum(scores) / len(scores), 1) if scores else 0,
            "highest": max(scores) if scores else 0,
            "lowest": min(scores) if scores else 0
        }
        
        processing_time = (time.time() - start_time) * 1000
        
        logger.info(f"Parsed and scored {len(scored_contacts)} contacts in {processing_time:.0f}ms")
        
        return ParseAndScoreResponse(
            success=True,
            contacts=scored_contacts,
            total_extracted=len(scored_contacts),
            score_distribution=distribution,
            warnings=parse_result.warnings,
            processing_time_ms=processing_time
        )
    
    finally:
        # Clean up temporary file
        try:
            file_path.unlink()
        except:
            pass


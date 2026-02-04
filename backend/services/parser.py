"""
Invite Automator Backend - Parser Service
Main orchestrator for file parsing that delegates to specialized parsers.
"""

import logging
import time
from typing import List, Optional, Tuple
from pathlib import Path

from models import (
    ExtractedContact, 
    ParseResult, 
    ColumnMapping,
    ExtractionConfidence
)
from services.pdf_parser import PDFParser
from services.csv_parser import CSVParser

logger = logging.getLogger(__name__)


class ParserService:
    """
    Main parser service that orchestrates file parsing.
    Delegates to specialized parsers based on file type.
    """
    
    SUPPORTED_EXTENSIONS = {
        '.pdf': 'pdf',
        '.csv': 'csv',
        '.xlsx': 'excel',
        '.xls': 'excel'
    }
    
    def __init__(self):
        self.pdf_parser = PDFParser()
        self.csv_parser = CSVParser()
    
    def parse_file(
        self,
        file_path: Path,
        column_mapping: Optional[ColumnMapping] = None,
        use_ai: bool = False
    ) -> ParseResult:
        """
        Parse a file and extract contacts.
        
        Args:
            file_path: Path to the uploaded file
            column_mapping: Optional explicit column mapping for CSV files
            use_ai: Whether to use AI for intelligent extraction
        
        Returns:
            ParseResult with extracted contacts and metadata
        """
        start_time = time.time()
        warnings: List[str] = []
        
        # Validate file exists
        if not file_path.exists():
            return ParseResult(
                success=False,
                contacts=[],
                total_extracted=0,
                warnings=["File not found"],
                processing_time_ms=0
            )
        
        # Get file type
        suffix = file_path.suffix.lower()
        file_type = self.SUPPORTED_EXTENSIONS.get(suffix)
        
        if not file_type:
            return ParseResult(
                success=False,
                contacts=[],
                total_extracted=0,
                warnings=[f"Unsupported file type: {suffix}"],
                processing_time_ms=0
            )
        
        # Parse based on file type
        try:
            if file_type == 'pdf':
                contacts = self.pdf_parser.parse(file_path)
                detected_columns = None
                suggested_mapping = None
            else:
                contacts = self.csv_parser.parse(file_path, column_mapping)
                detected_columns = self.csv_parser.detected_columns
                suggested_mapping = self.csv_parser.suggested_mapping
        
        except Exception as e:
            logger.exception(f"Error parsing file: {e}")
            return ParseResult(
                success=False,
                contacts=[],
                total_extracted=0,
                warnings=[f"Error parsing file: {str(e)}"],
                processing_time_ms=(time.time() - start_time) * 1000
            )
        
        # Generate warnings for low-confidence extractions
        low_confidence_count = sum(
            1 for c in contacts 
            if c.confidence == ExtractionConfidence.LOW
        )
        if low_confidence_count > 0:
            warnings.append(
                f"{low_confidence_count} contacts extracted with low confidence - "
                "please review before processing"
            )
        
        # Warn if no title/company data
        no_title_count = sum(1 for c in contacts if not c.title)
        no_company_count = sum(1 for c in contacts if not c.company)
        
        if no_title_count > len(contacts) * 0.5:
            warnings.append("Many contacts are missing job titles")
        if no_company_count > len(contacts) * 0.5:
            warnings.append("Many contacts are missing company information")
        
        processing_time = (time.time() - start_time) * 1000
        
        logger.info(
            f"Parsed {file_path.name}: {len(contacts)} contacts "
            f"in {processing_time:.0f}ms"
        )
        
        return ParseResult(
            success=True,
            contacts=contacts,
            total_extracted=len(contacts),
            warnings=warnings,
            detected_columns=detected_columns,
            suggested_mapping=suggested_mapping,
            processing_time_ms=processing_time
        )
    
    def get_file_preview(
        self, 
        file_path: Path, 
        rows: int = 5
    ) -> Tuple[List[str], List[List[str]]]:
        """
        Get a preview of CSV/Excel file contents for column mapping.
        
        Returns:
            Tuple of (column_names, data_rows)
        """
        suffix = file_path.suffix.lower()
        
        if suffix in ['.csv', '.xlsx', '.xls']:
            return self.csv_parser.get_preview(file_path, rows)
        
        return [], []
    
    def validate_file(self, file_path: Path, max_size_bytes: int) -> Tuple[bool, str]:
        """
        Validate a file before parsing.
        
        Returns:
            Tuple of (is_valid, error_message)
        """
        if not file_path.exists():
            return False, "File not found"
        
        # Check file size
        file_size = file_path.stat().st_size
        if file_size > max_size_bytes:
            max_mb = max_size_bytes / (1024 * 1024)
            return False, f"File too large. Maximum size is {max_mb:.1f}MB"
        
        if file_size == 0:
            return False, "File is empty"
        
        # Check extension
        suffix = file_path.suffix.lower()
        if suffix not in self.SUPPORTED_EXTENSIONS:
            supported = ', '.join(self.SUPPORTED_EXTENSIONS.keys())
            return False, f"Unsupported file type. Supported: {supported}"
        
        return True, ""


# Singleton instance
_parser_service: Optional[ParserService] = None


def get_parser_service() -> ParserService:
    """Get the parser service singleton."""
    global _parser_service
    if _parser_service is None:
        _parser_service = ParserService()
    return _parser_service

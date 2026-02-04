"""
Invite Automator Backend - CSV Parser Service
Handles extraction of contact information from CSV and Excel files.
"""

import re
import logging
from typing import List, Optional, Dict, Tuple
from pathlib import Path

import pandas as pd

from models import ExtractedContact, ExtractionConfidence, ColumnMapping

logger = logging.getLogger(__name__)


class CSVParser:
    """
    Professional CSV/Excel parser for extracting attendee information.
    Features:
    - Smart column detection
    - Flexible column mapping
    - Data validation and cleaning
    - Support for CSV, XLSX, XLS formats
    """
    
    EMAIL_PATTERN = re.compile(r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b')
    LINKEDIN_PATTERN = re.compile(r'(?:https?://)?(?:www\.)?linkedin\.com/in/[\w-]+/?')
    
    # Column name patterns for auto-detection
    COLUMN_PATTERNS = {
        'name': ['name', 'full name', 'attendee', 'participant', 'contact name', 'person'],
        'first_name': ['first name', 'first', 'given name', 'firstname', 'first_name', 'fname'],
        'last_name': ['last name', 'last', 'surname', 'family name', 'lastname', 'last_name', 'lname'],
        'title': ['title', 'job title', 'position', 'role', 'designation', 'job', 'occupation'],
        'company': ['company', 'organization', 'org', 'employer', 'firm', 'business', 'company name', 'organisation'],
        'email': ['email', 'e-mail', 'mail', 'email address', 'e mail'],
        'linkedin': ['linkedin', 'profile', 'linkedin url', 'linkedin profile', 'link']
    }
    
    def __init__(self):
        self.detected_columns: List[str] = []
        self.suggested_mapping: Optional[ColumnMapping] = None
    
    def parse(
        self, 
        file_path: Path,
        column_mapping: Optional[ColumnMapping] = None
    ) -> List[ExtractedContact]:
        """
        Parse a CSV or Excel file and extract contacts.
        
        Args:
            file_path: Path to the file
            column_mapping: Optional explicit column mapping
        
        Returns:
            List of extracted contacts
        """
        # Read the file into a DataFrame
        df = self._read_file(file_path)
        
        if df is None or df.empty:
            logger.warning(f"No data found in file: {file_path}")
            return []
        
        # Store detected columns
        self.detected_columns = df.columns.tolist()
        
        # Get or detect column mapping
        if column_mapping:
            mapping = self._mapping_to_dict(column_mapping)
        else:
            mapping = self._auto_detect_columns(df.columns.tolist())
            self.suggested_mapping = self._dict_to_mapping(mapping)
        
        # Extract contacts
        contacts = self._extract_contacts(df, mapping)
        
        logger.info(f"Extracted {len(contacts)} contacts from {file_path.name}")
        
        return contacts
    
    def _read_file(self, file_path: Path) -> Optional[pd.DataFrame]:
        """Read CSV or Excel file into a DataFrame."""
        suffix = file_path.suffix.lower()
        
        try:
            if suffix == '.csv':
                # Try different encodings
                for encoding in ['utf-8', 'latin-1', 'cp1252']:
                    try:
                        df = pd.read_csv(file_path, encoding=encoding)
                        return df
                    except UnicodeDecodeError:
                        continue
                logger.error(f"Could not decode CSV file with any encoding")
                return None
            
            elif suffix in ['.xlsx', '.xls']:
                df = pd.read_excel(file_path)
                return df
            
            else:
                logger.error(f"Unsupported file format: {suffix}")
                return None
        
        except Exception as e:
            logger.error(f"Error reading file {file_path}: {e}")
            return None
    
    def _auto_detect_columns(self, columns: List[str]) -> Dict[str, str]:
        """
        Auto-detect which columns map to which contact fields.
        Returns a dict mapping field names to column names.
        """
        mapping = {}
        columns_lower = {col.lower().strip(): col for col in columns}
        
        for field, patterns in self.COLUMN_PATTERNS.items():
            for pattern in patterns:
                # Exact match first
                if pattern in columns_lower:
                    mapping[field] = columns_lower[pattern]
                    break
                
                # Partial match
                for col_lower, col_original in columns_lower.items():
                    if pattern in col_lower or col_lower in pattern:
                        if field not in mapping:
                            mapping[field] = col_original
                        break
        
        # If we don't have a full name but have first/last, mark for combining
        if 'name' not in mapping and 'first_name' in mapping and 'last_name' in mapping:
            mapping['combine_name'] = True
        
        # If we still don't have a name column, try the first column that looks like names
        if 'name' not in mapping and not mapping.get('combine_name'):
            for col in columns:
                if col.lower() not in ['id', 'index', '#', 'no', 'number', 'row']:
                    mapping['name'] = col
                    break
        
        return mapping
    
    def _mapping_to_dict(self, mapping: ColumnMapping) -> Dict[str, str]:
        """Convert ColumnMapping model to dict."""
        result = {}
        
        if mapping.name_column:
            result['name'] = mapping.name_column
        if mapping.first_name_column:
            result['first_name'] = mapping.first_name_column
        if mapping.last_name_column:
            result['last_name'] = mapping.last_name_column
        if mapping.title_column:
            result['title'] = mapping.title_column
        if mapping.company_column:
            result['company'] = mapping.company_column
        if mapping.email_column:
            result['email'] = mapping.email_column
        if mapping.linkedin_column:
            result['linkedin'] = mapping.linkedin_column
        
        if 'first_name' in result and 'last_name' in result and 'name' not in result:
            result['combine_name'] = True
        
        return result
    
    def _dict_to_mapping(self, mapping: Dict[str, str]) -> ColumnMapping:
        """Convert dict to ColumnMapping model."""
        return ColumnMapping(
            name_column=mapping.get('name'),
            first_name_column=mapping.get('first_name'),
            last_name_column=mapping.get('last_name'),
            title_column=mapping.get('title'),
            company_column=mapping.get('company'),
            email_column=mapping.get('email'),
            linkedin_column=mapping.get('linkedin')
        )
    
    def _extract_contacts(self, df: pd.DataFrame, mapping: Dict[str, str]) -> List[ExtractedContact]:
        """Extract contacts from DataFrame using the column mapping."""
        contacts = []
        
        for idx, row in df.iterrows():
            contact = self._extract_contact_from_row(row, mapping, int(idx) + 2)  # +2 for header + 1-indexing
            if contact:
                contacts.append(contact)
        
        return contacts
    
    def _extract_contact_from_row(
        self, 
        row: pd.Series, 
        mapping: Dict[str, str],
        row_number: int
    ) -> Optional[ExtractedContact]:
        """Extract a single contact from a DataFrame row."""
        
        def get_value(field: str) -> Optional[str]:
            if field in mapping:
                col = mapping[field]
                if col in row.index:
                    val = row[col]
                    if pd.notna(val):
                        return str(val).strip()
            return None
        
        # Get name
        if mapping.get('combine_name'):
            first = get_value('first_name') or ""
            last = get_value('last_name') or ""
            name = f"{first} {last}".strip()
        else:
            name = get_value('name')
        
        # Skip if no valid name
        if not name or len(name) < 2:
            return None
        
        # Clean name (remove extra whitespace, numbers, etc.)
        name = self._clean_name(name)
        if not name:
            return None
        
        # Get other fields
        title = get_value('title')
        company = get_value('company')
        email = get_value('email')
        linkedin = get_value('linkedin')
        
        # Clean and validate fields
        title = self._clean_text(title)
        company = self._clean_text(company)
        email = self._validate_email(email)
        linkedin = self._validate_linkedin(linkedin)
        
        # Calculate confidence
        confidence = self._calculate_confidence(name, title, company, email)
        
        # Build raw text for debugging
        raw_text = " | ".join(f"{k}: {v}" for k, v in row.to_dict().items() if pd.notna(v))
        
        return ExtractedContact(
            name=name,
            title=title,
            company=company,
            email=email,
            linkedin_url=linkedin,
            confidence=confidence,
            row_number=row_number,
            raw_text=raw_text[:500]  # Limit raw text length
        )
    
    def _clean_name(self, name: str) -> Optional[str]:
        """Clean and validate a name."""
        if not name:
            return None
        
        # Remove extra whitespace
        name = ' '.join(name.split())
        
        # Remove leading/trailing punctuation
        name = name.strip('.,;:!?-_')
        
        # Check for invalid patterns
        if any(char.isdigit() for char in name):
            # Allow some numbers (like "John Smith III")
            if sum(c.isdigit() for c in name) > 2:
                return None
        
        # Must have at least 2 characters
        if len(name) < 2:
            return None
        
        # Can't be just whitespace or punctuation
        if not any(c.isalpha() for c in name):
            return None
        
        return name
    
    def _clean_text(self, text: Optional[str]) -> Optional[str]:
        """Clean a text field."""
        if not text:
            return None
        
        text = ' '.join(text.split())
        text = text.strip()
        
        if len(text) < 2:
            return None
        
        return text
    
    def _validate_email(self, email: Optional[str]) -> Optional[str]:
        """Validate and clean an email address."""
        if not email:
            return None
        
        email = email.strip().lower()
        
        if self.EMAIL_PATTERN.match(email):
            return email
        
        # Try to extract email from text
        match = self.EMAIL_PATTERN.search(email)
        if match:
            return match.group()
        
        return None
    
    def _validate_linkedin(self, url: Optional[str]) -> Optional[str]:
        """Validate and clean a LinkedIn URL."""
        if not url:
            return None
        
        url = url.strip()
        
        # Try to find LinkedIn URL in text
        match = self.LINKEDIN_PATTERN.search(url)
        if match:
            linkedin_url = match.group()
            # Ensure it starts with https
            if not linkedin_url.startswith('http'):
                linkedin_url = 'https://' + linkedin_url
            return linkedin_url
        
        return None
    
    def _calculate_confidence(
        self,
        name: Optional[str],
        title: Optional[str],
        company: Optional[str],
        email: Optional[str]
    ) -> ExtractionConfidence:
        """Calculate extraction confidence based on data completeness."""
        score = 0
        
        # Name with multiple words is more reliable
        if name and len(name.split()) >= 2:
            score += 2
        elif name:
            score += 1
        
        if title:
            score += 1
        if company:
            score += 1
        if email:
            score += 2  # Email adds more confidence
        
        if score >= 5:
            return ExtractionConfidence.HIGH
        elif score >= 3:
            return ExtractionConfidence.MEDIUM
        else:
            return ExtractionConfidence.LOW
    
    def get_preview(self, file_path: Path, rows: int = 5) -> Tuple[List[str], List[List[str]]]:
        """
        Get a preview of the file for column mapping UI.
        Returns (columns, data_rows).
        """
        df = self._read_file(file_path)
        
        if df is None or df.empty:
            return [], []
        
        columns = df.columns.tolist()
        data = df.head(rows).fillna('').astype(str).values.tolist()
        
        return columns, data

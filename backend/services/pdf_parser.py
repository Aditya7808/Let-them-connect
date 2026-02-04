"""
Invite Automator Backend - PDF Parser Service
Handles extraction of contact information from PDF files.
"""

import re
import logging
from typing import List, Optional, Tuple
from pathlib import Path

from models import ExtractedContact, ExtractionConfidence

logger = logging.getLogger(__name__)


class PDFParser:
    """
    Professional PDF parser that extracts attendee information from various PDF formats.
    Supports:
    - Table-based PDFs (event attendee lists)
    - Text-based PDFs (name directories)
    - Multi-column layouts
    """
    
    # Common patterns for extracting contact info
    EMAIL_PATTERN = re.compile(r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b')
    LINKEDIN_PATTERN = re.compile(r'(?:https?://)?(?:www\.)?linkedin\.com/in/[\w-]+/?')
    
    # Common job title keywords for detection
    TITLE_KEYWORDS = [
        'ceo', 'cto', 'cfo', 'coo', 'cmo', 'cio',
        'founder', 'co-founder', 'cofounder',
        'president', 'vice president', 'vp',
        'director', 'head of', 'chief',
        'manager', 'lead', 'senior', 'junior',
        'engineer', 'developer', 'designer',
        'analyst', 'consultant', 'specialist',
        'coordinator', 'associate', 'assistant',
        'partner', 'principal', 'executive'
    ]
    
    def __init__(self):
        self.pdfplumber = None
        self.fitz = None
        self._init_libraries()
    
    def _init_libraries(self):
        """Lazy load PDF libraries."""
        try:
            import pdfplumber
            self.pdfplumber = pdfplumber
        except ImportError:
            logger.warning("pdfplumber not available")
        
        try:
            import fitz  # PyMuPDF
            self.fitz = fitz
        except ImportError:
            logger.warning("PyMuPDF not available")
    
    def parse(self, file_path: Path) -> List[ExtractedContact]:
        """
        Parse a PDF file and extract contacts.
        Uses multiple strategies to handle different PDF formats.
        """
        contacts = []
        
        # Strategy 1: Try table extraction first (most structured)
        table_contacts = self._extract_from_tables(file_path)
        if table_contacts:
            logger.info(f"Extracted {len(table_contacts)} contacts from tables")
            contacts.extend(table_contacts)
        
        # Strategy 2: If no tables, try text extraction
        if not contacts:
            text_contacts = self._extract_from_text(file_path)
            if text_contacts:
                logger.info(f"Extracted {len(text_contacts)} contacts from text")
                contacts.extend(text_contacts)
        
        # Deduplicate contacts
        contacts = self._deduplicate(contacts)
        
        return contacts
    
    def _extract_from_tables(self, file_path: Path) -> List[ExtractedContact]:
        """Extract contacts from PDF tables using pdfplumber."""
        if not self.pdfplumber:
            return []
        
        contacts = []
        
        try:
            with self.pdfplumber.open(str(file_path)) as pdf:
                for page_num, page in enumerate(pdf.pages):
                    tables = page.extract_tables()
                    
                    for table in tables:
                        if not table or len(table) < 2:
                            continue
                        
                        # First row is usually headers
                        headers = self._normalize_headers(table[0])
                        column_map = self._detect_columns(headers)
                        
                        if not column_map.get('name'):
                            continue
                        
                        # Process data rows
                        for row_num, row in enumerate(table[1:], start=2):
                            contact = self._extract_contact_from_row(row, column_map, row_num)
                            if contact:
                                contacts.append(contact)
        
        except Exception as e:
            logger.error(f"Error extracting tables from PDF: {e}")
        
        return contacts
    
    def _extract_from_text(self, file_path: Path) -> List[ExtractedContact]:
        """Extract contacts from PDF text content using PyMuPDF."""
        if not self.fitz:
            return []
        
        contacts = []
        
        try:
            doc = self.fitz.open(str(file_path))
            full_text = ""
            
            for page in doc:
                full_text += page.get_text()
            
            doc.close()
            
            # Try to parse the text
            contacts = self._parse_text_content(full_text)
        
        except Exception as e:
            logger.error(f"Error extracting text from PDF: {e}")
        
        return contacts
    
    def _normalize_headers(self, headers: List[Optional[str]]) -> List[str]:
        """Normalize header row values."""
        return [
            str(h).lower().strip() if h else ""
            for h in headers
        ]
    
    def _detect_columns(self, headers: List[str]) -> dict:
        """
        Detect which columns contain which contact fields.
        Returns a mapping of field -> column index.
        """
        column_map = {}
        
        name_keywords = ['name', 'full name', 'attendee', 'participant', 'contact']
        first_name_keywords = ['first name', 'first', 'given name', 'firstname']
        last_name_keywords = ['last name', 'last', 'surname', 'family name', 'lastname']
        title_keywords = ['title', 'job title', 'position', 'role', 'designation']
        company_keywords = ['company', 'organization', 'org', 'employer', 'firm', 'business']
        email_keywords = ['email', 'e-mail', 'mail', 'email address']
        linkedin_keywords = ['linkedin', 'profile', 'url']
        
        for idx, header in enumerate(headers):
            header_lower = header.lower()
            
            # Check for each field type
            if any(kw in header_lower for kw in name_keywords) and 'name' not in column_map:
                column_map['name'] = idx
            elif any(kw in header_lower for kw in first_name_keywords):
                column_map['first_name'] = idx
            elif any(kw in header_lower for kw in last_name_keywords):
                column_map['last_name'] = idx
            elif any(kw in header_lower for kw in title_keywords):
                column_map['title'] = idx
            elif any(kw in header_lower for kw in company_keywords):
                column_map['company'] = idx
            elif any(kw in header_lower for kw in email_keywords):
                column_map['email'] = idx
            elif any(kw in header_lower for kw in linkedin_keywords):
                column_map['linkedin'] = idx
        
        # If we found first/last but no full name, mark that we need to combine
        if 'first_name' in column_map and 'last_name' in column_map and 'name' not in column_map:
            column_map['combine_name'] = True
        
        return column_map
    
    def _extract_contact_from_row(
        self, 
        row: List[Optional[str]], 
        column_map: dict,
        row_num: int
    ) -> Optional[ExtractedContact]:
        """Extract a contact from a table row."""
        
        def get_value(key: str) -> Optional[str]:
            if key in column_map and column_map[key] < len(row):
                val = row[column_map[key]]
                return str(val).strip() if val else None
            return None
        
        # Get name
        if column_map.get('combine_name'):
            first = get_value('first_name') or ""
            last = get_value('last_name') or ""
            name = f"{first} {last}".strip()
        else:
            name = get_value('name')
        
        if not name or len(name) < 2:
            return None
        
        # Get other fields
        title = get_value('title')
        company = get_value('company')
        email = get_value('email')
        linkedin = get_value('linkedin')
        
        # Validate email format
        if email and not self.EMAIL_PATTERN.match(email):
            email = None
        
        # Determine confidence
        confidence = self._calculate_confidence(name, title, company, email)
        
        return ExtractedContact(
            name=name,
            title=title,
            company=company,
            email=email,
            linkedin_url=linkedin,
            confidence=confidence,
            row_number=row_num,
            raw_text=" | ".join(str(c) for c in row if c)
        )
    
    def _parse_text_content(self, text: str) -> List[ExtractedContact]:
        """Parse unstructured text content to extract contacts."""
        contacts = []
        
        # Try to find structured patterns like "Name - Title at Company"
        # or "Name\nTitle\nCompany"
        
        lines = text.split('\n')
        current_contact = {}
        
        for line in lines:
            line = line.strip()
            if not line:
                # Empty line might indicate end of a contact
                if current_contact.get('name'):
                    contact = self._build_contact_from_dict(current_contact)
                    if contact:
                        contacts.append(contact)
                    current_contact = {}
                continue
            
            # Check for email in line
            email_match = self.EMAIL_PATTERN.search(line)
            if email_match:
                current_contact['email'] = email_match.group()
                line = line.replace(email_match.group(), '').strip()
            
            # Check for LinkedIn URL
            linkedin_match = self.LINKEDIN_PATTERN.search(line)
            if linkedin_match:
                current_contact['linkedin'] = linkedin_match.group()
                line = line.replace(linkedin_match.group(), '').strip()
            
            # Try to parse "Name - Title at Company" format
            if ' - ' in line or ' at ' in line.lower():
                parts = re.split(r'\s+-\s+|\s+at\s+', line, flags=re.IGNORECASE)
                if len(parts) >= 2:
                    if self._looks_like_name(parts[0]):
                        current_contact['name'] = parts[0].strip()
                        remaining = ' '.join(parts[1:])
                        if ' at ' in remaining.lower():
                            title_company = remaining.split(' at ', 1)
                            current_contact['title'] = title_company[0].strip()
                            if len(title_company) > 1:
                                current_contact['company'] = title_company[1].strip()
                        else:
                            current_contact['title'] = remaining.strip()
                        continue
            
            # If line looks like a name and we don't have one
            if not current_contact.get('name') and self._looks_like_name(line):
                current_contact['name'] = line
            # If we have a name and line looks like a title
            elif current_contact.get('name') and not current_contact.get('title') and self._looks_like_title(line):
                current_contact['title'] = line
            # If we have name and title, this might be company
            elif current_contact.get('name') and current_contact.get('title') and not current_contact.get('company'):
                current_contact['company'] = line
        
        # Don't forget the last contact
        if current_contact.get('name'):
            contact = self._build_contact_from_dict(current_contact)
            if contact:
                contacts.append(contact)
        
        return contacts
    
    def _looks_like_name(self, text: str) -> bool:
        """Check if text looks like a person's name."""
        # Should have at least 2 words, no numbers, reasonable length
        words = text.split()
        if len(words) < 2 or len(words) > 5:
            return False
        if any(char.isdigit() for char in text):
            return False
        if len(text) < 3 or len(text) > 100:
            return False
        # Check for common non-name patterns
        if any(kw in text.lower() for kw in ['http', 'www', '@', '.com', 'inc', 'ltd', 'llc']):
            return False
        return True
    
    def _looks_like_title(self, text: str) -> bool:
        """Check if text looks like a job title."""
        text_lower = text.lower()
        return any(kw in text_lower for kw in self.TITLE_KEYWORDS)
    
    def _build_contact_from_dict(self, data: dict) -> Optional[ExtractedContact]:
        """Build an ExtractedContact from a dictionary."""
        name = data.get('name')
        if not name or len(name) < 2:
            return None
        
        return ExtractedContact(
            name=name,
            title=data.get('title'),
            company=data.get('company'),
            email=data.get('email'),
            linkedin_url=data.get('linkedin'),
            confidence=ExtractionConfidence.LOW,  # Text extraction is less reliable
            raw_text=str(data)
        )
    
    def _calculate_confidence(
        self, 
        name: Optional[str],
        title: Optional[str],
        company: Optional[str],
        email: Optional[str]
    ) -> ExtractionConfidence:
        """Calculate extraction confidence based on data completeness."""
        score = 0
        
        if name and len(name.split()) >= 2:
            score += 2
        elif name:
            score += 1
        
        if title:
            score += 1
        if company:
            score += 1
        if email:
            score += 1
        
        if score >= 4:
            return ExtractionConfidence.HIGH
        elif score >= 2:
            return ExtractionConfidence.MEDIUM
        else:
            return ExtractionConfidence.LOW
    
    def _deduplicate(self, contacts: List[ExtractedContact]) -> List[ExtractedContact]:
        """Remove duplicate contacts based on name similarity."""
        seen_names = {}
        unique_contacts = []
        
        for contact in contacts:
            name_key = contact.name.lower().strip()
            
            if name_key in seen_names:
                # Keep the one with more data
                existing = seen_names[name_key]
                existing_score = sum([
                    bool(existing.title),
                    bool(existing.company),
                    bool(existing.email)
                ])
                new_score = sum([
                    bool(contact.title),
                    bool(contact.company),
                    bool(contact.email)
                ])
                
                if new_score > existing_score:
                    # Replace with better record
                    idx = unique_contacts.index(existing)
                    unique_contacts[idx] = contact
                    seen_names[name_key] = contact
            else:
                seen_names[name_key] = contact
                unique_contacts.append(contact)
        
        return unique_contacts

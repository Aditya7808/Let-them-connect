# Invite Automator Backend

FastAPI-based backend for PDF/CSV parsing and contact extraction.

## Features

- **PDF Parsing**: Extract contacts from table-based and text-based PDFs
- **CSV/Excel Parsing**: Smart column detection with flexible mapping
- **Data Validation**: Email validation, deduplication, confidence scoring
- **RESTful API**: Clean endpoints with proper error handling

## Project Structure

```
backend/
├── main.py              # FastAPI application entry point
├── config.py            # Configuration management
├── models.py            # Pydantic data models
├── requirements.txt     # Python dependencies
├── .env.example         # Environment variables template
├── routes/
│   └── parse.py         # File parsing API routes
└── services/
    ├── parser.py        # Main parser orchestrator
    ├── pdf_parser.py    # PDF extraction logic
    └── csv_parser.py    # CSV/Excel extraction logic
```

## Setup

### 1. Create Virtual Environment

```bash
cd backend
python -m venv venv
venv\Scripts\activate  # Windows
# or
source venv/bin/activate  # Linux/Mac
```

### 2. Install Dependencies

```bash
pip install -r requirements.txt
```

### 3. Configure Environment

```bash
copy .env.example .env
# Edit .env with your settings
```

### 4. Run the Server

```bash
python main.py
# or
uvicorn main:app --reload
```

Server runs at http://localhost:8000

## API Endpoints

### Health Check
```
GET /health
```

### Upload File
```
POST /api/parse/upload
Content-Type: multipart/form-data

file: (PDF/CSV/XLSX file)
```

### Extract Contacts
```
POST /api/parse/extract/{file_id}
Content-Type: multipart/form-data

Optional fields:
- name_column: Column name for full name
- title_column: Column name for job title
- company_column: Column name for company
- email_column: Column name for email
```

### Upload and Extract (Single Request)
```
POST /api/parse/upload-and-extract
Content-Type: multipart/form-data

file: (PDF/CSV/XLSX file)
Optional column mapping fields...
```

### Preview File (CSV/Excel)
```
GET /api/parse/preview/{file_id}?rows=5
```

### Cleanup
```
DELETE /api/parse/cleanup/{file_id}
```

## API Documentation

- Swagger UI: http://localhost:8000/docs
- ReDoc: http://localhost:8000/redoc

## Response Format

### ParseResult
```json
{
  "success": true,
  "contacts": [
    {
      "name": "John Doe",
      "title": "CEO",
      "company": "TechCorp",
      "email": "john@techcorp.com",
      "linkedin_url": null,
      "confidence": "high",
      "row_number": 2
    }
  ],
  "total_extracted": 1,
  "warnings": [],
  "detected_columns": ["Name", "Title", "Company", "Email"],
  "suggested_mapping": {...},
  "processing_time_ms": 123.45
}
```

## Development

### Running Tests
```bash
pytest
```

### Code Style
The project uses type hints throughout. Run mypy for type checking:
```bash
mypy .
```

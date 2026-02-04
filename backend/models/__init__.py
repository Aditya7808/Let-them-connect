"""
Invite Automator Backend - Models Package
"""

# Import from queue models
from models.queue import (
    QueueItemStatus,
    QueueItemBase,
    QueueItem,
    QueueStats,
    ScheduleConfig,
    AddToQueueRequest,
    AddToQueueResponse,
    QueueStatusResponse
)

# Import from base models - using relative import from parent
import sys
import importlib.util
from pathlib import Path

# Add parent directory to path to import from models.py
# We use a specific name for the module to avoid conflict with the 'models' package
parent_dir = Path(__file__).parent.parent
spec = importlib.util.spec_from_file_location("base_models", parent_dir / "models.py")
base_models = importlib.util.module_from_spec(spec)
sys.modules["base_models"] = base_models
spec.loader.exec_module(base_models)

# Import all classes from base_models
ContactStatus = base_models.ContactStatus
ExtractionConfidence = base_models.ExtractionConfidence
ContactBase = base_models.ContactBase
ExtractedContact = base_models.ExtractedContact
ScoredContact = base_models.ScoredContact
QueuedContact = base_models.QueuedContact
FileUploadResponse = base_models.FileUploadResponse
ColumnMapping = base_models.ColumnMapping
ParseRequest = base_models.ParseRequest
ParseResult = base_models.ParseResult
EventBase = base_models.EventBase
Event = base_models.Event
HealthResponse = base_models.HealthResponse
ErrorResponse = base_models.ErrorResponse

__all__ = [
    # Queue models
    'QueueItemStatus',
    'QueueItemBase',
    'QueueItem',
    'QueueStats',
    'ScheduleConfig',
    'AddToQueueRequest',
    'AddToQueueResponse',
    'QueueStatusResponse',
    # Base models
    'ContactStatus',
    'ExtractionConfidence',
    'ContactBase',
    'ExtractedContact',
    'ScoredContact',
    'QueuedContact',
    'FileUploadResponse',
    'ColumnMapping',
    'ParseRequest',
    'ParseResult',
    'EventBase',
    'Event',
    'HealthResponse',
    'ErrorResponse',
]



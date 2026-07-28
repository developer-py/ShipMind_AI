# ================================================
# MODELS.PY — Pydantic Models
# ================================================

from pydantic import BaseModel
from typing import Optional, List
from datetime import datetime

class DocumentUpload(BaseModel):
    success: bool
    document_id: str
    filename: str
    chunks: int
    message: str

class ChatRequest(BaseModel):
    document_id: str
    message: str
    search_type: Optional[str] = "hybrid"

class DocumentInfo(BaseModel):
    document_id: str
    filename: str
    chunks: int
    created_at: str
    file_type: str

class AnalyticsData(BaseModel):
    total_documents: int
    total_queries: int
    avg_response_time: float
    popular_topics: List[str]
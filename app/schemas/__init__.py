"""Pydantic schemas for invoice processing."""
from datetime import datetime
from enum import Enum
from typing import List, Optional
from pydantic import BaseModel, Field, validator


class DocumentType(str, Enum):
    """Classification labels for documents."""
    STANDARD_INVOICE = "standard_invoice"
    CREDIT_NOTE = "credit_note"
    UNKNOWN = "unknown"


class ProcessingStatus(str, Enum):
    """Document processing status."""
    SUCCESS = "success"
    PARTIAL = "partial"
    FAILED = "failed"


class LineItem(BaseModel):
    """Individual line item in an invoice."""
    description: str = Field(..., min_length=1)
    quantity: float = Field(..., gt=0)
    amount: float = Field(..., ge=0)

    class Config:
        json_schema_extra = {
            "example": {
                "description": "Professional Services",
                "quantity": 10.0,
                "amount": 5000.00
            }
        }


class InvoiceData(BaseModel):
    """Extracted and validated invoice data."""
    document_type: DocumentType
    vendor_name: str = Field(..., min_length=1)
    invoice_number: str = Field(..., min_length=1)
    invoice_date: str = Field(..., pattern=r"^\d{4}-\d{2}-\d{2}$")
    line_items: List[LineItem]
    total_amount: float = Field(..., ge=0)

    class Config:
        json_schema_extra = {
            "example": {
                "document_type": "standard_invoice",
                "vendor_name": "Acme Corp",
                "invoice_number": "INV-2024-001",
                "invoice_date": "2024-01-15",
                "line_items": [
                    {
                        "description": "Professional Services",
                        "quantity": 10.0,
                        "amount": 5000.00
                    }
                ],
                "total_amount": 5000.00
            }
        }


class ProcessInvoiceRequest(BaseModel):
    """API request payload for invoice processing."""
    sender: str = Field(..., min_length=1)
    subject: str = Field(..., min_length=1)
    attachment_path: str = Field(..., min_length=1)

    class Config:
        json_schema_extra = {
            "example": {
                "sender": "vendor@example.com",
                "subject": "Invoice INV-2024-001",
                "attachment_path": "/path/to/invoice.pdf"
            }
        }


class ProcessInvoiceResponse(BaseModel):
    """API response for invoice processing."""
    status: ProcessingStatus
    document_id: str
    message: str
    invoice_data: Optional[InvoiceData] = None
    route: Optional[str] = None
    error_reason: Optional[str] = None
    timestamp: datetime = Field(default_factory=datetime.utcnow)


class AuditLog(BaseModel):
    """Audit log entry for every processed document."""
    document_id: str
    status: ProcessingStatus
    route: str
    reason: str
    timestamp: datetime = Field(default_factory=datetime.utcnow)

    class Config:
        json_schema_extra = {
            "example": {
                "document_id": "doc-2024-001",
                "status": "success",
                "route": "invoices_csv",
                "reason": "Successfully processed and routed",
                "timestamp": "2024-01-15T10:30:00"
            }
        }


class ValidationResult(BaseModel):
    """Result of invoice validation."""
    is_valid: bool
    errors: List[str] = []
    warnings: List[str] = []
    recovered: bool = False

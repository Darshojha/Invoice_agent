"""Extraction Agent - extracts structured invoice fields using LLM."""
import logging
from typing import Any, Dict, Optional
from app.services.llm_service import LLMService
from app.schemas import InvoiceData

logger = logging.getLogger(__name__)


class ExtractionAgent:
    """Agent responsible for extracting structured invoice data."""

    def __init__(self, llm_service: LLMService):
        """Initialize extraction agent.
        
        Args:
            llm_service: LLM service instance
        """
        self.llm_service = llm_service

    async def extract_invoice_data(
        self,
        text: str,
        document_type: Optional[str] = None,
    ) -> tuple[Optional[InvoiceData], bool]:
        """Extract structured invoice data using LLM.
        
        Args:
            text: Extracted document text
            
        Returns:
            Tuple of (invoice_data, success)
        """
        try:
            result = await self.llm_service.extract_invoice_fields(
                text,
                document_type=document_type,
            )

            # Build InvoiceData object
            upstream_document_type = (document_type or "").lower()
            if upstream_document_type not in {"standard_invoice", "credit_note", "unknown"}:
                upstream_document_type = ""

            extracted_document_type = upstream_document_type or result.get("document_type") or "standard_invoice"
            if extracted_document_type not in {"standard_invoice", "credit_note", "unknown"}:
                extracted_document_type = "standard_invoice"

            extracted_data = {
                "document_type": extracted_document_type,
                "vendor_name": result.get("vendor_name") or "Unknown Vendor",
                "invoice_number": result.get("invoice_number") or "N/A",
                "invoice_date": result.get("invoice_date") or "1970-01-01",
                "line_items": result.get("line_items") or [],
                "total_amount": result.get("total_amount") or 0.0
            }

            invoice_data = InvoiceData(**extracted_data)
            
            logger.info(
                f"Invoice data extracted: {invoice_data.invoice_number} "
                f"from {invoice_data.vendor_name} "
                f"(Total: ${invoice_data.total_amount:,.2f})"
            )

            return invoice_data, True

        except Exception as e:
            logger.error(f"Extraction error: {str(e)}")
            return None, False

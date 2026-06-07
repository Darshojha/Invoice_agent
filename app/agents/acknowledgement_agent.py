"""Acknowledgement Agent - generates acknowledgement messages."""
import logging
from typing import Optional
from app.schemas import InvoiceData
from app.services.logging_service import LoggingService

logger = logging.getLogger(__name__)


class AcknowledgementAgent:
    """Agent responsible for generating acknowledgement messages."""

    def __init__(self, logging_service: LoggingService):
        """Initialize acknowledgement agent.
        
        Args:
            logging_service: Logging service instance
        """
        self.logging_service = logging_service

    async def generate_acknowledgement(
        self,
        document_id: str,
        invoice_data: Optional[InvoiceData],
        status: str
    ) -> tuple[str, bool]:
        """Generate acknowledgement message.
        
        Args:
            document_id: Unique document identifier
            invoice_data: Extracted invoice data
            status: Processing status (success, partial, failed)
            
        Returns:
            Tuple of (acknowledgement_message, success)
        """
        try:
            message = ""

            if status == "success" and invoice_data:
                message = (
                    f"Invoice {invoice_data.invoice_number} received and "
                    f"processed successfully. Total amount: "
                    f"${invoice_data.total_amount:,.2f}."
                )
            elif status == "partial" and invoice_data:
                message = (
                    f"Invoice {invoice_data.invoice_number} processed with warnings. "
                    f"Please review. Amount: ${invoice_data.total_amount:,.2f}."
                )
            elif status == "failed":
                message = (
                    f"Document {document_id} could not be processed. "
                    f"Please resubmit or contact support."
                )
            else:
                message = f"Document {document_id} processed."

            # Log acknowledgement
            self.logging_service.log_acknowledgement({
                "document_id": document_id,
                "message": message,
                "status": status,
                "vendor_name": invoice_data.vendor_name if invoice_data else "N/A",
                "invoice_number": invoice_data.invoice_number if invoice_data else "N/A"
            })

            # Console log
            logger.info(f"Acknowledgement: {message}")
            print(f"✓ {message}")

            return message, True

        except Exception as e:
            logger.error(f"Acknowledgement generation error: {str(e)}")
            return "", False

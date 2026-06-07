"""Routing Agent - routes invoices based on classification and amount."""
import logging
from typing import Optional
from app.schemas import InvoiceData, DocumentType
from app.services.logging_service import LoggingService
from app.services.slack_service import SlackService

logger = logging.getLogger(__name__)


class RoutingAgent:
    """Agent responsible for routing documents to appropriate destinations."""

    def __init__(
        self,
        logging_service: LoggingService,
        slack_service: SlackService,
        high_amount_threshold: float = 50000
    ):
        """Initialize routing agent.
        
        Args:
            logging_service: Logging service instance
            slack_service: Slack service instance
            high_amount_threshold: Threshold for high-value invoices
        """
        self.logging_service = logging_service
        self.slack_service = slack_service
        self.high_amount_threshold = high_amount_threshold

    async def route_document(
        self,
        document_id: str,
        invoice_data: Optional[InvoiceData]
    ) -> tuple[str, bool]:
        """Route document based on type and amount.
        
        Args:
            document_id: Unique document identifier
            invoice_data: Extracted invoice data
            
        Returns:
            Tuple of (route, success)
        """
        try:
            route = ""
            success = True

            # Route 1: Unknown documents to human review
            if invoice_data is None or invoice_data.document_type == DocumentType.UNKNOWN:
                route = "human_review"
                self.logging_service.log_human_review({
                    "document_id": document_id,
                    "reason": "Document type unknown",
                    "vendor_name": invoice_data.vendor_name if invoice_data else "N/A"
                })
                logger.info(f"Routed {document_id} to human review (unknown type)")
                return route, success

            # Route 2: High-value invoices to Slack
            if (
                invoice_data
                and invoice_data.total_amount > self.high_amount_threshold
            ):
                route = "slack_notification"
                notification_success = await self.slack_service.send_notification(
                    vendor_name=invoice_data.vendor_name,
                    invoice_number=invoice_data.invoice_number,
                    total_amount=invoice_data.total_amount,
                    document_id=document_id
                )
                
                if not notification_success:
                    self.logging_service.log_notification_failure({
                        "document_id": document_id,
                        "reason": "Slack notification failed",
                        "vendor": invoice_data.vendor_name,
                        "amount": invoice_data.total_amount
                    })

                logger.info(
                    f"Routed {document_id} to Slack "
                    f"(high-value: ${invoice_data.total_amount:,.2f})"
                )

            # Route 3: Normal invoices to CSV
            if route == "" or route == "slack_notification":
                # Add CSV route (can be in addition to Slack for high-value)
                route = "invoices_csv"
                logger.info(
                    f"Routed {document_id} to CSV storage "
                    f"(${invoice_data.total_amount:,.2f})"
                )

            return route, success

        except Exception as e:
            logger.error(f"Routing error: {str(e)}")
            return "error", False

"""Slack notification service."""
import logging
from typing import Optional
import requests

logger = logging.getLogger(__name__)


class SlackService:
    """Service for sending Slack notifications."""

    def __init__(self, webhook_url: Optional[str] = None):
        """Initialize Slack service.
        
        Args:
            webhook_url: Slack webhook URL for notifications
        """
        self.webhook_url = webhook_url

    async def send_notification(
        self,
        vendor_name: str,
        invoice_number: str,
        total_amount: float,
        document_id: str
    ) -> bool:
        """Send high-value invoice notification to Slack.
        
        Args:
            vendor_name: Name of vendor
            invoice_number: Invoice number
            total_amount: Total invoice amount
            document_id: Document identifier
            
        Returns:
            True if successful, False otherwise
        """
        if not self.webhook_url:
            logger.warning("Slack webhook URL not configured")
            return False

        message = {
            "text": "🎯 High-Value Invoice Alert",
            "blocks": [
                {
                    "type": "section",
                    "text": {
                        "type": "mrkdwn",
                        "text": f"*High-Value Invoice Detected*\n\n"
                                f"*Vendor:* {vendor_name}\n"
                                f"*Invoice #:* {invoice_number}\n"
                                f"*Amount:* ${total_amount:,.2f}\n"
                                f"*Document ID:* {document_id}"
                    }
                },
                {
                    "type": "context",
                    "elements": [
                        {
                            "type": "mrkdwn",
                            "text": f"Exceeds high-value threshold (${total_amount:,.2f})"
                        }
                    ]
                }
            ]
        }

        try:
            response = requests.post(
                self.webhook_url,
                json=message,
                timeout=10
            )
            
            if response.status_code == 200:
                logger.info(f"Slack notification sent for {document_id}")
                return True
            else:
                logger.error(
                    f"Slack notification failed: {response.status_code} - {response.text}"
                )
                return False
        except Exception as e:
            logger.error(f"Error sending Slack notification: {str(e)}")
            return False

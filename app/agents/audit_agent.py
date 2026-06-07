"""Audit Agent - creates audit entries for every document."""
import logging
from datetime import datetime
from app.schemas import ProcessingStatus
from app.services.logging_service import LoggingService

logger = logging.getLogger(__name__)


class AuditAgent:
    """Agent responsible for creating audit entries."""

    def __init__(self, logging_service: LoggingService):
        """Initialize audit agent.
        
        Args:
            logging_service: Logging service instance
        """
        self.logging_service = logging_service

    async def create_audit_entry(
        self,
        document_id: str,
        status: ProcessingStatus,
        route: str,
        reason: str
    ) -> bool:
        """Create audit entry for processed document.
        
        Args:
            document_id: Unique document identifier
            status: Processing status (success, partial, failed)
            route: Routing destination
            reason: Reason for status
            
        Returns:
            True if audit logged successfully
        """
        try:
            audit_entry = {
                "document_id": document_id,
                "status": status.value,
                "route": route,
                "reason": reason,
                "timestamp": datetime.utcnow().isoformat()
            }

            self.logging_service.log_audit(audit_entry)

            logger.info(
                f"Audit entry created: {document_id} - "
                f"Status: {status.value}, Route: {route}"
            )

            return True

        except Exception as e:
            logger.error(f"Audit entry creation error: {str(e)}")
            return False

"""Ingestion Agent - receives documents from webhook or local folder."""
import logging
from pathlib import Path
from typing import Optional
from datetime import datetime
import uuid

logger = logging.getLogger(__name__)


class IngestionAgent:
    """Agent responsible for receiving and validating document submissions."""

    def __init__(self):
        """Initialize ingestion agent."""
        self.processed_documents = set()

    async def ingest_document(
        self,
        attachment_path: str,
        sender: str,
        subject: str
    ) -> tuple[str, bool]:
        """Ingest a document from external source.
        
        Args:
            attachment_path: Path to the document file
            sender: Email or identifier of sender
            subject: Email subject
            
        Returns:
            Tuple of (document_id, success)
        """
        try:
            path = Path(attachment_path)

            if not path.exists():
                logger.error(f"File not found: {attachment_path}")
                return "", False

            if path.suffix.lower() not in {'.pdf', '.png', '.jpg', '.jpeg'}:
                logger.error(f"Unsupported file type: {path.suffix}")
                return "", False

            # Generate unique document ID
            document_id = self._generate_document_id()

            logger.info(
                f"Document ingested: {document_id} "
                f"from {sender} (file: {path.name})"
            )

            return document_id, True

        except Exception as e:
            logger.error(f"Ingestion error: {str(e)}")
            return "", False

    def _generate_document_id(self) -> str:
        """Generate unique document ID.
        
        Returns:
            Unique document identifier
        """
        timestamp = datetime.utcnow().strftime("%Y%m%d%H%M%S")
        unique_id = str(uuid.uuid4())[:8]
        return f"doc-{timestamp}-{unique_id}"

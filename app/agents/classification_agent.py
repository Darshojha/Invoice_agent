"""Classification Agent - classifies document type using LLM."""
import logging
from typing import Any, Dict
from app.services.llm_service import LLMService
from app.schemas import DocumentType

logger = logging.getLogger(__name__)


class ClassificationAgent:
    """Agent responsible for classifying document types."""

    def __init__(self, llm_service: LLMService):
        """Initialize classification agent.
        
        Args:
            llm_service: LLM service instance
        """
        self.llm_service = llm_service

    async def classify_document(self, text: str) -> tuple[DocumentType, float, bool]:
        """Classify document type using LLM.
        
        Args:
            text: Extracted document text
            
        Returns:
            Tuple of (document_type, confidence, success)
        """
        try:
            result = await self.llm_service.classify_document(text)

            doc_type_str = result.get("document_type", "unknown").lower()
            
            # Map to valid DocumentType enum
            if doc_type_str == "standard_invoice":
                doc_type = DocumentType.STANDARD_INVOICE
            elif doc_type_str == "credit_note":
                doc_type = DocumentType.CREDIT_NOTE
            else:
                doc_type = DocumentType.UNKNOWN

            confidence = float(result.get("confidence", 0.0))
            reason = result.get("reason", "Classification completed")

            logger.info(
                f"Document classified as {doc_type.value} "
                f"(confidence: {confidence:.2%}) - {reason}"
            )

            return doc_type, confidence, True

        except Exception as e:
            logger.error(f"Classification error: {str(e)}")
            return DocumentType.UNKNOWN, 0.0, False

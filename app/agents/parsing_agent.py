"""Parsing Agent - extracts text from documents."""
import logging
from app.services.file_parsing_service import FileParsingService

logger = logging.getLogger(__name__)


class ParsingAgent:
    """Agent responsible for parsing documents and extracting raw text."""

    def __init__(self, file_service: FileParsingService):
        """Initialize parsing agent.
        
        Args:
            file_service: File parsing service instance
        """
        self.file_service = file_service

    async def parse_document(self, file_path: str) -> tuple[str, bool]:
        """Parse document and extract raw text.
        
        Args:
            file_path: Path to document file
            
        Returns:
            Tuple of (extracted_text, success)
        """
        try:
            text = await self.file_service.parse_file(file_path)
            
            if not text or not text.strip():
                logger.warning(f"No text extracted from: {file_path}")
                return "", False

            logger.info(f"Successfully parsed document: {file_path}")
            return text, True

        except FileNotFoundError as e:
            logger.error(f"File not found: {str(e)}")
            return "", False
        except ValueError as e:
            logger.error(f"Invalid file format: {str(e)}")
            return "", False
        except Exception as e:
            logger.error(f"Parsing error: {str(e)}")
            return "", False

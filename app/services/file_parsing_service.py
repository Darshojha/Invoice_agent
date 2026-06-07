"""File parsing service for PDFs and images."""
import logging
from pathlib import Path
from typing import Optional
import pdfplumber
from PIL import Image, ImageEnhance, ImageFilter, ImageOps
import pytesseract

logger = logging.getLogger(__name__)


class FileParsingService:
    """Service for parsing PDF and image files."""

    SUPPORTED_EXTENSIONS = {'.pdf', '.png', '.jpg', '.jpeg'}

    def __init__(self, tesseract_path: Optional[str] = None):
        """Initialize file parsing service.
        
        Args:
            tesseract_path: Optional path to tesseract executable
        """
        if tesseract_path:
            pytesseract.pytesseract.pytesseract_cmd = tesseract_path

    async def parse_file(self, file_path: str) -> str:
        """Parse document and extract text.
        
        Args:
            file_path: Path to document file
            
        Returns:
            Extracted text from document
            
        Raises:
            FileNotFoundError: If file doesn't exist
            ValueError: If file format not supported
        """
        path = Path(file_path)

        if not path.exists():
            raise FileNotFoundError(f"File not found: {file_path}")

        if path.suffix.lower() not in self.SUPPORTED_EXTENSIONS:
            raise ValueError(
                f"Unsupported file format: {path.suffix}. "
                f"Supported: {self.SUPPORTED_EXTENSIONS}"
            )

        if path.suffix.lower() == '.pdf':
            return await self._parse_pdf(file_path)
        else:
            return await self._parse_image(file_path)

    async def _parse_pdf(self, file_path: str) -> str:
        """Extract text from PDF using pdfplumber.
        
        Args:
            file_path: Path to PDF file
            
        Returns:
            Extracted text
        """
        try:
            text_parts = []
            with pdfplumber.open(file_path) as pdf:
                for page_num, page in enumerate(pdf.pages, 1):
                    try:
                        # Extract text
                        text = page.extract_text() or ""
                        if text.strip():
                            text_parts.append(text)
                        
                        # Extract tables if present
                        tables = page.extract_tables()
                        if tables:
                            for table in tables:
                                for row in table:
                                    text_parts.append(" | ".join(str(cell or "") for cell in row))
                    except Exception as e:
                        logger.warning(f"Error parsing PDF page {page_num}: {str(e)}")
                        continue

            text = "\n".join(text_parts)
            if not text.strip():
                raise ValueError("No text extracted from PDF")
            return text
        except Exception as e:
            logger.error(f"PDF parsing error: {str(e)}")
            raise

    async def _parse_image(self, file_path: str) -> str:
        """Extract text from image using OCR.
        
        Args:
            file_path: Path to image file
            
        Returns:
            Extracted text
        """
        try:
            with Image.open(file_path) as source_image:
                image = ImageOps.exif_transpose(source_image)
                best_text = ""
                best_score = float("-inf")

                for variant in self._build_ocr_variants(image):
                    text = self._run_ocr(variant)
                    score = self._score_ocr_text(text, variant)
                    if score > best_score:
                        best_text = text
                        best_score = score

                if not best_text.strip():
                    raise ValueError("No text extracted from image")

                return best_text
        except Exception as e:
            logger.error(f"Image OCR error: {str(e)}")
            raise

    def _build_ocr_variants(self, image: Image.Image) -> list[Image.Image]:
        """Create multiple OCR-ready image variants for difficult scans."""
        base = image.convert("L")
        variants: list[Image.Image] = []

        resized = self._resize_for_ocr(base)
        variants.append(resized)

        contrast = ImageOps.autocontrast(base)
        variants.append(self._resize_for_ocr(contrast))

        enhanced = ImageEnhance.Sharpness(contrast).enhance(2.0)
        enhanced = ImageEnhance.Contrast(enhanced).enhance(1.8)
        variants.append(self._resize_for_ocr(enhanced))

        blurred = enhanced.filter(ImageFilter.MedianFilter(size=3))
        variants.append(self._threshold_image(self._resize_for_ocr(blurred), cutoff=170))
        variants.append(self._threshold_image(self._resize_for_ocr(contrast), cutoff=150))

        return variants

    def _resize_for_ocr(self, image: Image.Image) -> Image.Image:
        """Upscale small images before OCR."""
        width, height = image.size
        if width < 1600:
            scale = max(2, min(4, 1600 // max(width, 1)))
            image = image.resize((width * scale, height * scale))
        return image

    def _threshold_image(self, image: Image.Image, cutoff: int = 160) -> Image.Image:
        """Convert grayscale image to a clean black/white scan."""
        return image.point(lambda pixel: 0 if pixel < cutoff else 255, mode="1")

    def _run_ocr(self, image: Image.Image) -> str:
        """Run Tesseract with multiple page segmentation settings."""
        configs = [
            "--oem 3 --psm 6",
            "--oem 3 --psm 4",
            "--oem 3 --psm 11",
        ]

        best_text = ""
        best_score = float("-inf")

        for config in configs:
            text = pytesseract.image_to_string(image, config=config)
            score = self._score_ocr_text(text, image)
            if score > best_score:
                best_text = text
                best_score = score

        return best_text

    def _score_ocr_text(self, text: str, image: Image.Image) -> float:
        """Score OCR output so the parser can keep the best pass."""
        normalized = " ".join(text.split())
        if not normalized:
            return float("-inf")

        keywords = (
            "invoice",
            "total",
            "amount",
            "date",
            "bill to",
            "vendor",
            "tax",
            "subtotal",
        )
        keyword_hits = sum(1 for keyword in keywords if keyword in normalized.lower())
        digit_count = sum(1 for char in normalized if char.isdigit())
        letter_count = sum(1 for char in normalized if char.isalpha())
        density_bonus = min(len(normalized), 2500) / 250.0

        confidence_bonus = 0.0
        try:
            data = pytesseract.image_to_data(image, config="--oem 3 --psm 6", output_type=pytesseract.Output.DICT)
            conf_values = [
                float(conf)
                for conf in data.get("conf", [])
                if str(conf).strip() not in {"", "-1"}
            ]
            if conf_values:
                confidence_bonus = max(0.0, sum(conf_values) / len(conf_values)) / 10.0
        except Exception:
            confidence_bonus = 0.0

        return (
            (keyword_hits * 8.0)
            + (digit_count * 0.3)
            + (letter_count * 0.05)
            + density_bonus
            + confidence_bonus
        )

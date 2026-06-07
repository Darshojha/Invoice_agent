"""Validation Agent - validates extracted invoice data."""
import logging
from typing import Optional
from pydantic import ValidationError
from app.schemas import InvoiceData, ValidationResult, ProcessingStatus

logger = logging.getLogger(__name__)


class ValidationAgent:
    """Agent responsible for validating extracted invoice data."""

    async def validate_invoice(
        self,
        invoice_data: Optional[InvoiceData]
    ) -> tuple[ValidationResult, bool]:
        """Validate invoice data using Pydantic.
        
        Args:
            invoice_data: Invoice data to validate
            
        Returns:
            Tuple of (validation_result, success)
        """
        validation_result = ValidationResult(is_valid=False, errors=[], warnings=[])
        
        try:
            if invoice_data is None:
                validation_result.errors.append("Invoice data is None")
                return validation_result, False

            # Check required fields
            if not invoice_data.vendor_name or invoice_data.vendor_name == "Unknown Vendor":
                validation_result.warnings.append("Vendor name is missing or unknown")

            if not invoice_data.invoice_number or invoice_data.invoice_number == "N/A":
                validation_result.warnings.append("Invoice number is missing")

            if invoice_data.invoice_date == "1970-01-01":
                validation_result.warnings.append("Invoice date is missing")

            if not invoice_data.line_items:
                validation_result.errors.append("No line items found")
                return validation_result, False

            if invoice_data.total_amount <= 0:
                validation_result.errors.append("Total amount must be greater than 0")
                return validation_result, False

            # If we have warnings but no errors, it's partially valid
            if validation_result.warnings and not validation_result.errors:
                validation_result.is_valid = True
                logger.warning(
                    f"Invoice {invoice_data.invoice_number} is valid with warnings: "
                    f"{', '.join(validation_result.warnings)}"
                )
                return validation_result, True

            # No errors or warnings
            if not validation_result.errors:
                validation_result.is_valid = True
                logger.info(f"Invoice {invoice_data.invoice_number} validation passed")
                return validation_result, True

            return validation_result, False

        except ValidationError as e:
            for error in e.errors():
                validation_result.errors.append(f"{error['loc'][0]}: {error['msg']}")
            logger.error(f"Validation error: {str(e)}")
            return validation_result, False
        except Exception as e:
            validation_result.errors.append(f"Unexpected validation error: {str(e)}")
            logger.error(f"Unexpected validation error: {str(e)}")
            return validation_result, False

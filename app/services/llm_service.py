"""LLM Service for OpenAI interactions."""
import asyncio
import json
import logging
import os
import re
from datetime import datetime
from typing import Any, Dict, Optional

from dateutil import parser as date_parser
from openai import OpenAI

logger = logging.getLogger(__name__)


class LLMService:
    """Service for interacting with OpenAI API."""

    def __init__(
        self,
        api_key: Optional[str],
        base_url: Optional[str] = None,
        model: Optional[str] = None,
    ):
        """Initialize LLM service with API key."""
        self.enabled = bool(api_key)
        resolved_base_url = base_url or os.getenv("OPENAI_BASE_URL")
        client_kwargs: Dict[str, Any] = {"api_key": api_key}
        if resolved_base_url:
            client_kwargs["base_url"] = resolved_base_url
        self.client = OpenAI(**client_kwargs) if api_key else None
        default_model = "openai/gpt-4o" if resolved_base_url else "gpt-4o-mini"
        self.model = model or os.getenv("OPENAI_MODEL", default_model)
        self.temperature = 0

    async def classify_document(self, text: str) -> Dict[str, Any]:
        """Classify document type using LLM.
        
        Args:
            text: Extracted document text
            
        Returns:
            Classification result with type and confidence
        """
        prompt = f"""Classify this document as one of: standard_invoice, credit_note, or unknown.
Use document headers, wording, totals, and refund language.
Return ONLY valid JSON with no markdown, no additional text.

Document text:
{text[:5000]}

Response format:
{{"document_type": "standard_invoice|credit_note|unknown", "confidence": 0.0-1.0, "reason": "brief reason"}}"""

        if not self.enabled:
            return self._fallback_classify(text)

        try:
            response = await self._call_llm_with_retry(prompt)
            return self._normalize_classification(self._parse_json_response(response), text)
        except Exception as exc:
            logger.warning("Falling back to heuristic classification: %s", exc)
            return self._fallback_classify(text)

    async def extract_invoice_fields(
        self,
        text: str,
        document_type: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Extract structured invoice fields using LLM.
        
        Args:
            text: Extracted document text
            
        Returns:
            Extracted invoice data
        """
        classification_hint = document_type or "unknown"
        prompt = f"""Extract invoice information from this text.
Use every available clue from the body, headers, totals, table rows, and footer.
If values are missing, return null rather than inventing data.
Return ONLY valid JSON with no markdown, no additional text.

Document classification hint: {classification_hint}

Document text:
{text[:5000]}

Response format:
{{
  "vendor_name": "string",
  "invoice_number": "string",
  "invoice_date": "YYYY-MM-DD",
  "line_items": [
    {{"description": "string", "quantity": 1.0, "amount": 100.0}}
  ],
  "total_amount": 100.0
}}

If a field cannot be found, use null. Ensure all numbers are numeric types, not strings."""

        if not self.enabled:
            return self._fallback_extract(text, document_type=document_type)

        try:
            response = await self._call_llm_with_retry(prompt)
            return self._normalize_extraction(
                self._parse_json_response(response),
                text=text,
                document_type=document_type,
            )
        except Exception as exc:
            logger.warning("Falling back to heuristic extraction: %s", exc)
            return self._fallback_extract(text, document_type=document_type)

    async def _call_llm_with_retry(self, prompt: str) -> str:
        """Call OpenAI API with retry logic.
        
        Args:
            prompt: The prompt to send to LLM
            
        Returns:
            LLM response text
        """
        if not self.client:
            raise RuntimeError("OpenAI client is not configured")

        for attempt in range(3):
            try:
                # Run blocking call in executor to avoid blocking event loop
                loop = asyncio.get_event_loop()
                message = await loop.run_in_executor(
                    None,
                    self._call_openai_api,
                    prompt
                )
                return message
            except Exception as e:
                if attempt == 2:  # Last attempt
                    logger.error(f"LLM API error after 3 attempts: {str(e)}")
                    raise
                else:
                    wait_time = 2 ** attempt  # Exponential backoff
                    logger.warning(f"LLM API error (attempt {attempt + 1}), retrying in {wait_time}s: {str(e)}")
                    await asyncio.sleep(wait_time)

    def _call_openai_api(self, prompt: str) -> str:
        """Blocking call to OpenAI API.
        
        Args:
            prompt: The prompt to send to LLM
            
        Returns:
            LLM response text
        """
        try:
            message = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {
                        "role": "system",
                        "content": "You are a document processing assistant. Return only valid JSON with no markdown formatting."
                    },
                    {
                        "role": "user",
                        "content": prompt
                    }
                ],
                temperature=self.temperature,
                max_tokens=2000,
                response_format={"type": "json_object"},
            )
            return message.choices[0].message.content.strip()
        except Exception as e:
            logger.error(f"OpenAI API error: {str(e)}")
            raise

    def _parse_json_response(self, response: str) -> Dict[str, Any]:
        """Parse JSON response from LLM.
        
        Args:
            response: Raw response from LLM
            
        Returns:
            Parsed JSON as dictionary
        """
        try:
            # Try direct parsing first
            return json.loads(response)
        except json.JSONDecodeError as e:
            logger.warning(f"JSON parse error: {str(e)}. Attempting repair.")
            # Try to repair JSON
            repaired = self._repair_json(response)
            try:
                return json.loads(repaired)
            except json.JSONDecodeError:
                logger.error(f"Failed to repair JSON: {response}")
                raise ValueError(f"Invalid JSON response from LLM: {response}")

    def _repair_json(self, text: str) -> str:
        """Attempt to repair malformed JSON.
        
        Args:
            text: Potentially malformed JSON
            
        Returns:
            Repaired JSON string
        """
        # Remove common markdown artifacts
        text = text.strip()
        if text.startswith("```json"):
            text = text[7:]
        if text.startswith("```"):
            text = text[3:]
        if text.endswith("```"):
            text = text[:-3]
        
        text = text.strip()
        return text

    def _normalize_classification(self, result: Dict[str, Any], text: str) -> Dict[str, Any]:
        """Normalize classification output from either the model or fallback heuristics."""
        doc_type = str(result.get("document_type", "unknown") or "unknown").lower()
        if doc_type not in {"standard_invoice", "credit_note", "unknown"}:
            doc_type = "unknown"

        confidence = result.get("confidence", 0.0)
        try:
            confidence_value = max(0.0, min(1.0, float(confidence)))
        except (TypeError, ValueError):
            confidence_value = 0.0

        reason = str(result.get("reason", "") or "").strip()
        if not reason:
            reason = self._fallback_classify(text).get("reason", "Classification completed")

        return {
            "document_type": doc_type,
            "confidence": confidence_value,
            "reason": reason,
        }

    def _fallback_classify(self, text: str) -> Dict[str, Any]:
        """Simple heuristic classification when the model is unavailable."""
        lowered = text.lower()
        if "credit note" in lowered or "credit memo" in lowered or "refund" in lowered:
            return {
                "document_type": "credit_note",
                "confidence": 0.72,
                "reason": "Keyword match from invoice text",
            }

        if "invoice" in lowered or "invoice number" in lowered or "bill to" in lowered:
            return {
                "document_type": "standard_invoice",
                "confidence": 0.66,
                "reason": "Heuristic invoice detection",
            }

        return {
            "document_type": "unknown",
            "confidence": 0.35,
            "reason": "Could not confidently identify the document",
        }

    def _normalize_extraction(
        self,
        result: Dict[str, Any],
        text: str,
        document_type: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Normalize model output into the invoice schema shape."""
        fallback = self._fallback_extract(text, document_type=document_type)

        context_doc_type = str(document_type or "").lower()
        if context_doc_type not in {"standard_invoice", "credit_note", "unknown"}:
            context_doc_type = ""

        result_doc_type = str(result.get("document_type") or "").lower()
        if result_doc_type not in {"standard_invoice", "credit_note", "unknown"}:
            result_doc_type = ""

        normalized_doc_type = context_doc_type or result_doc_type or fallback["document_type"]

        vendor_name = str(result.get("vendor_name") or fallback["vendor_name"] or "Unknown Vendor").strip()
        invoice_number = str(result.get("invoice_number") or fallback["invoice_number"] or "N/A").strip()
        invoice_date = self._normalize_date(result.get("invoice_date")) or fallback["invoice_date"]

        line_items = self._normalize_line_items(result.get("line_items"), fallback["line_items"])
        total_amount = self._parse_amount(result.get("total_amount"))
        if total_amount <= 0:
            line_total = round(sum(item["amount"] for item in line_items), 2)
            total_amount = line_total if line_total > 0 else self._parse_amount(fallback["total_amount"])

        if total_amount <= 0 and line_items:
            total_amount = round(sum(item["amount"] for item in line_items), 2)

        if not line_items and total_amount > 0:
            line_items = [
                {
                    "description": "Extracted invoice total",
                    "quantity": 1.0,
                    "amount": total_amount,
                }
            ]

        return {
            "document_type": normalized_doc_type,
            "vendor_name": vendor_name or fallback["vendor_name"],
            "invoice_number": invoice_number or fallback["invoice_number"],
            "invoice_date": invoice_date,
            "line_items": line_items,
            "total_amount": round(total_amount, 2),
        }

    def _fallback_extract(self, text: str, document_type: Optional[str] = None) -> Dict[str, Any]:
        """Extract common invoice fields with heuristics."""
        vendor_name = self._extract_vendor_name(text)
        invoice_number = self._extract_invoice_number(text)
        invoice_date = self._extract_date(text)
        line_items = self._extract_line_items(text)
        total_amount = self._extract_amount(text)

        if not line_items and total_amount > 0:
            line_items.append(
                {
                    "description": "Extracted invoice total",
                    "quantity": 1.0,
                    "amount": total_amount,
                }
            )

        if total_amount <= 0 and line_items:
            total_amount = round(sum(item["amount"] for item in line_items), 2)

        return {
            "document_type": (document_type or "standard_invoice").lower()
            if (document_type or "standard_invoice").lower() in {"standard_invoice", "credit_note", "unknown"}
            else "standard_invoice",
            "vendor_name": vendor_name.strip(),
            "invoice_number": invoice_number.strip(),
            "invoice_date": invoice_date,
            "line_items": line_items,
            "total_amount": round(total_amount, 2),
        }

    def _normalize_line_items(
        self,
        line_items: Any,
        fallback_items: list[Dict[str, Any]],
    ) -> list[Dict[str, Any]]:
        """Normalize line item structures into the internal schema shape."""
        candidates = line_items if isinstance(line_items, list) else []
        normalized: list[Dict[str, Any]] = []

        for item in candidates:
            if not isinstance(item, dict):
                continue

            description = str(item.get("description") or item.get("name") or "Invoice line item").strip()
            quantity = self._parse_amount(item.get("quantity"))
            if quantity <= 0:
                quantity = 1.0

            amount = self._parse_amount(item.get("amount"))
            if amount <= 0:
                amount = self._parse_amount(item.get("total"))

            if amount <= 0 and "unit_price" in item:
                amount = self._parse_amount(item.get("unit_price")) * quantity

            if amount <= 0:
                continue

            normalized.append(
                {
                    "description": description,
                    "quantity": round(quantity, 2),
                    "amount": round(amount, 2),
                }
            )

        if normalized:
            return normalized

        return fallback_items

    def _extract_vendor_name(self, text: str) -> str:
        """Try to recover a vendor name from invoice headers."""
        patterns = [
            r"(?im)^(?:vendor|supplier|seller|from|bill from|billed from)\s*[:\-]\s*([^\n\r]+)$",
            r"(?im)^(?:vendor|supplier|seller|from|bill from|billed from)\s+([^\n\r]+)$",
            r"(?im)^(?:remit to|pay to)\s*[:\-]\s*([^\n\r]+)$",
        ]
        for pattern in patterns:
            match = re.search(pattern, text)
            if match:
                candidate = match.group(1).strip()
                if candidate:
                    return candidate

        lines = [line.strip() for line in text.splitlines() if line.strip()]
        for line in lines[:8]:
            if any(keyword in line.lower() for keyword in ("invoice", "bill to", "ship to", "date", "total", "amount due")):
                continue
            if len(line) > 2 and len(line) < 80:
                return line

        return "Unknown Vendor"

    def _extract_invoice_number(self, text: str) -> str:
        """Recover the invoice number with permissive matching."""
        patterns = [
            r"(?im)^(?:invoice\s*(?:no|number|#|id)?)\s*[:\-]?\s*([A-Z0-9][A-Z0-9\-\/_.]+)\s*$",
            r"(?im)^(?:inv(?:oice)?)\s*[:#\-]?\s*([A-Z0-9][A-Z0-9\-\/_.]+)\s*$",
            r"(?i)\binvoice\s*(?:number|no|#|id)\s*[:\- ]\s*([A-Z0-9][A-Z0-9\-\/_.]+)",
        ]
        return self._extract_first_match(text, patterns, default="N/A")

    def _extract_first_match(
        self,
        text: str,
        patterns: list[str],
        default: str,
    ) -> str:
        for pattern in patterns:
            match = re.search(pattern, text, flags=re.IGNORECASE | re.MULTILINE)
            if match:
                return match.group(1).strip()
        return default

    def _extract_date(self, text: str) -> str:
        patterns = [
            r"(?im)^(?:invoice\s*date|date|due\s*date)\s*[:\-]?\s*([A-Za-z0-9,\-/ ]{6,30})\s*$",
        ]
        for pattern in patterns:
            match = re.search(pattern, text, flags=re.IGNORECASE | re.MULTILINE)
            if match:
                candidate = match.group(1).strip()
                try:
                    parsed = date_parser.parse(candidate, fuzzy=True)
                    return parsed.date().isoformat()
                except Exception:
                    continue
        return "1970-01-01"

    def _extract_amount(self, text: str) -> float:
        patterns = [
            r"(?im)^(?:grand\s*total|invoice\s*total|total\s*due|amount\s*due|balance\s*due|amount)\s*[:\-\$ ]*\$?([0-9][0-9,]*(?:\.[0-9]{1,2})?)\s*$",
        ]
        for pattern in patterns:
            match = re.search(pattern, text, flags=re.IGNORECASE | re.MULTILINE)
            if match:
                raw = match.group(1).replace(",", "")
                try:
                    return float(raw)
                except ValueError:
                    continue

        currency_match = re.findall(r"\$([0-9][0-9,]*(?:\.[0-9]{1,2})?)", text)
        if currency_match:
            try:
                return float(currency_match[-1].replace(",", ""))
            except ValueError:
                return 0.0

        return 0.0

    def _extract_line_items(self, text: str) -> list[Dict[str, Any]]:
        """Pull line items from table-like invoice text."""
        line_items: list[Dict[str, Any]] = []
        for raw_line in text.splitlines():
            line = raw_line.strip()
            if not line:
                continue
            if self._looks_like_total_line(line):
                continue

            amount_matches = re.findall(r"\$?([0-9][0-9,]*(?:\.[0-9]{1,2})?)", line)
            if not amount_matches:
                continue

            description = re.sub(r"\s*\|\s*", " ", line)
            description = re.sub(r"\$?[0-9][0-9,]*(?:\.[0-9]{1,2})?", "", description).strip(" :-|")
            if len(description) < 3:
                continue

            amount = self._parse_amount(amount_matches[-1])
            if amount <= 0:
                continue

            quantity = 1.0
            quantity_match = re.search(r"\b(\d+(?:\.\d+)?)\s*(?:x|qty|quantity)\b", line, flags=re.IGNORECASE)
            if quantity_match:
                quantity = self._parse_amount(quantity_match.group(1)) or 1.0

            line_items.append(
                {
                    "description": description[:160],
                    "quantity": round(quantity, 2),
                    "amount": round(amount, 2),
                }
            )

        return line_items

    def _looks_like_total_line(self, line: str) -> bool:
        lowered = line.lower()
        return any(
            keyword in lowered
            for keyword in (
                "grand total",
                "invoice total",
                "amount due",
                "total due",
                "balance due",
                "subtotal",
                "tax",
            )
        )

    def _parse_amount(self, value: Any) -> float:
        """Convert a number-like value into a float safely."""
        if value is None:
            return 0.0
        if isinstance(value, (int, float)):
            return float(value)
        if isinstance(value, str):
            cleaned = value.strip().replace(",", "")
            cleaned = cleaned.replace("$", "")
            try:
                return float(cleaned)
            except ValueError:
                return 0.0
        return 0.0

    def _normalize_date(self, value: Any) -> str:
        """Normalize various date inputs to ISO format."""
        if value in (None, "", 0):
            return ""
        if isinstance(value, str):
            candidate = value.strip()
            try:
                parsed = date_parser.parse(candidate, fuzzy=True)
                return parsed.date().isoformat()
            except Exception:
                return ""
        return ""

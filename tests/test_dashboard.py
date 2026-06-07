"""Unit tests for dashboard helpers and fallback LLM behavior."""
import asyncio
import json
import tempfile
from pathlib import Path

from app.services.dashboard_service import DashboardService
from app.services.llm_service import LLMService


def test_dashboard_summary_and_activity():
    """Dashboard data should be derived from log files."""
    with tempfile.TemporaryDirectory() as temp_dir:
        logs = Path(temp_dir)

        (logs / "audit_log.json").write_text(
            json.dumps(
                [
                    {
                        "document_id": "doc-1",
                        "status": "success",
                        "route": "invoices_csv",
                        "reason": "ok",
                        "timestamp": "2026-06-07T10:00:00",
                    },
                    {
                        "document_id": "doc-2",
                        "status": "partial",
                        "route": "human_review",
                        "reason": "needs review",
                        "timestamp": "2026-06-07T11:00:00",
                    },
                ]
            ),
            encoding="utf-8",
        )
        (logs / "human_review_log.json").write_text(
            json.dumps(
                [
                    {
                        "document_id": "doc-2",
                        "reason": "needs review",
                        "timestamp": "2026-06-07T11:00:00",
                    },
                    {
                        "document_id": "doc-2",
                        "reason": "Document type unknown",
                        "timestamp": "2026-06-07T11:05:00",
                    }
                ]
            ),
            encoding="utf-8",
        )
        (logs / "notification_log.json").write_text(
            json.dumps(
                [
                    {
                        "document_id": "doc-3",
                        "reason": "Slack notification failed",
                        "timestamp": "2026-06-07T12:00:00",
                    }
                ]
            ),
            encoding="utf-8",
        )
        (logs / "extraction_review_log.json").write_text(
            json.dumps(
                [
                    {
                        "document_id": "doc-1",
                        "classification": {
                            "document_type": "standard_invoice",
                            "confidence": 0.94,
                            "success": True,
                        },
                        "raw_text_excerpt": "Invoice INV-1 from Acme Corp total $120.50",
                        "extracted_fields": {
                            "document_type": "standard_invoice",
                            "vendor_name": "Acme",
                            "invoice_number": "INV-1",
                            "invoice_date": "2026-06-07",
                            "line_items": [
                                {"description": "Service", "quantity": 1, "amount": 120.5}
                            ],
                            "total_amount": 120.5,
                        },
                        "extraction_status": "success",
                        "summary": "Acme | INV-1 | $120.50",
                        "timestamp": "2026-06-07T10:05:00",
                    }
                ]
            ),
            encoding="utf-8",
        )
        (logs / "invoices.csv").write_text(
            "document_id,vendor_name,invoice_number,invoice_date,total_amount,line_item_count,timestamp\n"
            "doc-1,Acme,INV-1,2026-06-07,120.5,1,2026-06-07T10:00:00\n",
            encoding="utf-8",
        )

        service = DashboardService(logs_dir=str(logs))
        summary = service.load_summary()
        activity = service.recent_activity(limit=3)

        assert summary["counts"]["processed"] == 2
        assert summary["counts"]["success"] == 1
        assert summary["counts"]["human_review"] == 1
        assert summary["counts"]["extraction_reviews"] == 1
        assert summary["financials"]["total_amount"] == 120.5
        assert summary["latest"]["human_review"]["reason"] == "Document type unknown"
        assert summary["latest"]["extraction_review"]["summary"] == "Acme | INV-1 | $120.50"
        assert len(activity) == 3
        assert activity[0]["timestamp"] == "2026-06-07T12:00:00"


def test_llm_service_fallback_without_key():
    """The app should still produce usable heuristics without OpenAI."""
    service = LLMService(api_key=None)

    classification = asyncio.run(service.classify_document("Invoice from Acme Corp total $125.00"))
    extraction = asyncio.run(
        service.extract_invoice_fields(
            "Invoice Date: 2026-06-07\nInvoice Number: INV-123\nVendor: Acme Corp\nTotal: $125.00"
        )
    )

    assert classification["document_type"] in {"standard_invoice", "unknown"}
    assert extraction["vendor_name"] == "Acme Corp"
    assert extraction["invoice_number"] == "INV-123"

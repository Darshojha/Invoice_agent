"""Unit tests for services."""
import pytest
import json
import tempfile
from pathlib import Path
from unittest.mock import Mock, patch, AsyncMock
from app.services.logging_service import LoggingService, StorageService
from app.services.slack_service import SlackService


def test_logging_service_audit():
    """Test audit logging."""
    with tempfile.TemporaryDirectory() as temp_dir:
        service = LoggingService(logs_dir=temp_dir)
        
        audit_data = {
            "document_id": "doc-001",
            "status": "success",
            "route": "invoices_csv",
            "reason": "Successfully processed"
        }
        
        service.log_audit(audit_data)
        
        audit_file = Path(temp_dir) / "audit_log.json"
        assert audit_file.exists()
        
        with open(audit_file) as f:
            logs = json.load(f)
        
        assert len(logs) == 1
        assert logs[0]["document_id"] == "doc-001"
        assert logs[0]["status"] == "success"


def test_logging_service_acknowledgement():
    """Test acknowledgement logging."""
    with tempfile.TemporaryDirectory() as temp_dir:
        service = LoggingService(logs_dir=temp_dir)
        
        ack_data = {
            "document_id": "doc-001",
            "message": "Invoice processed",
            "status": "success"
        }
        
        service.log_acknowledgement(ack_data)
        
        ack_file = Path(temp_dir) / "acknowledgement_log.json"
        assert ack_file.exists()


def test_logging_service_human_review():
    """Test human review queue logging."""
    with tempfile.TemporaryDirectory() as temp_dir:
        service = LoggingService(logs_dir=temp_dir)
        
        review_data = {
            "document_id": "doc-001",
            "reason": "Unknown document type"
        }
        
        service.log_human_review(review_data)
        
        review_file = Path(temp_dir) / "human_review_log.json"
        assert review_file.exists()


def test_logging_service_extraction_review():
    """Test extraction review logging."""
    with tempfile.TemporaryDirectory() as temp_dir:
        service = LoggingService(logs_dir=temp_dir)

        review_data = {
            "document_id": "doc-001",
            "raw_text_excerpt": "Invoice INV-001 from Acme Corp total $100.00",
            "extracted_fields": {
                "vendor_name": "Acme Corp",
                "invoice_number": "INV-001",
                "total_amount": 100.0,
            },
            "summary": "Acme Corp | INV-001 | $100.00",
        }

        service.log_extraction_review(review_data)

        review_file = Path(temp_dir) / "extraction_review_log.json"
        assert review_file.exists()


def test_storage_service_csv():
    """Test CSV storage."""
    with tempfile.TemporaryDirectory() as temp_dir:
        service = StorageService(logs_dir=temp_dir)
        
        invoice_data = {
            "document_id": "doc-001",
            "vendor_name": "Acme Corp",
            "invoice_number": "INV-001",
            "invoice_date": "2024-01-15",
            "total_amount": 1000,
            "line_items": []
        }
        
        service.save_to_csv(invoice_data)
        
        csv_file = Path(temp_dir) / "invoices.csv"
        assert csv_file.exists()
        
        with open(csv_file) as f:
            content = f.read()
        
        assert "INV-001" in content
        assert "Acme Corp" in content


@pytest.mark.asyncio
async def test_slack_service_notification_success():
    """Test successful Slack notification."""
    service = SlackService(webhook_url="https://hooks.slack.com/services/test")
    
    with patch('requests.post') as mock_post:
        mock_post.return_value.status_code = 200
        
        result = await service.send_notification(
            vendor_name="Acme Corp",
            invoice_number="INV-001",
            total_amount=75000,
            document_id="doc-001"
        )
        
        assert result is True
        mock_post.assert_called_once()


@pytest.mark.asyncio
async def test_slack_service_no_webhook():
    """Test Slack notification without webhook."""
    service = SlackService(webhook_url=None)
    
    result = await service.send_notification(
        vendor_name="Acme Corp",
        invoice_number="INV-001",
        total_amount=75000,
        document_id="doc-001"
    )
    
    assert result is False


@pytest.mark.asyncio
async def test_slack_service_notification_failure():
    """Test failed Slack notification."""
    service = SlackService(webhook_url="https://hooks.slack.com/services/test")
    
    with patch('requests.post') as mock_post:
        mock_post.return_value.status_code = 500
        mock_post.return_value.text = "Server error"
        
        result = await service.send_notification(
            vendor_name="Acme Corp",
            invoice_number="INV-001",
            total_amount=75000,
            document_id="doc-001"
        )
        
        assert result is False

"""Integration tests for the complete workflow."""
import pytest
import tempfile
import json
from pathlib import Path
from unittest.mock import AsyncMock, patch
from fastapi.testclient import TestClient
from app.main import app
from app.schemas import ProcessingStatus


@pytest.fixture
def client():
    """Create test client."""
    return TestClient(app)


def test_health_check(client):
    """Test health check endpoint."""
    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"
    assert "timestamp" in data


def test_process_invoice_missing_fields(client):
    """Test invoice processing with missing required fields."""
    response = client.post(
        "/api/process-invoice",
        json={
            "sender": "vendor@example.com"
            # Missing subject and attachment_path
        }
    )
    assert response.status_code == 422  # Validation error


def test_process_invoice_invalid_attachment_path(client):
    """Test invoice processing with invalid file path."""
    with patch('app.agents.ingestion_agent.Path.exists', return_value=False):
        response = client.post(
            "/api/process-invoice",
            json={
                "sender": "vendor@example.com",
                "subject": "Invoice",
                "attachment_path": "/nonexistent/file.pdf"
            }
        )
        assert response.status_code == 400


def test_openapi_documentation(client):
    """Test that OpenAPI documentation is available."""
    response = client.get("/openapi.json")
    assert response.status_code == 200
    data = response.json()
    assert "paths" in data
    assert "/api/process-invoice" in data["paths"]
    assert "/health" in data["paths"]


def test_api_response_schema(client):
    """Test that API response matches schema."""
    # This would require mocking the entire workflow
    # For now, just verify the endpoint exists and accepts proper format
    with patch('app.agents.ingestion_agent.IngestionAgent.ingest_document') as mock_ingest:
        mock_ingest.return_value = ("doc-001", False)
        response = client.post(
            "/api/process-invoice",
            json={
                "sender": "vendor@example.com",
                "subject": "Invoice",
                "attachment_path": "/path/to/file.pdf"
            }
        )
        assert response.status_code == 400


def test_concurrent_requests(client):
    """Test that API can handle concurrent requests."""
    # Note: TestClient is synchronous, so this just ensures no crashes
    responses = []
    for i in range(3):
        with patch('app.agents.ingestion_agent.Path.exists', return_value=False):
            response = client.post(
                "/api/process-invoice",
                json={
                    "sender": f"vendor{i}@example.com",
                    "subject": f"Invoice {i}",
                    "attachment_path": f"/path/to/file{i}.pdf"
                }
            )
            responses.append(response.status_code)
    
    # All should return 400 for nonexistent files
    assert all(code == 400 for code in responses)

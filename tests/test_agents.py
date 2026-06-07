"""Unit tests for agents."""
import pytest
from unittest.mock import Mock, AsyncMock, patch
from app.agents.ingestion_agent import IngestionAgent
from app.agents.classification_agent import ClassificationAgent
from app.agents.extraction_agent import ExtractionAgent
from app.agents.validation_agent import ValidationAgent
from app.schemas import DocumentType, InvoiceData, LineItem


@pytest.mark.asyncio
async def test_ingestion_agent_valid_pdf():
    """Test ingestion of valid PDF document."""
    agent = IngestionAgent()
    
    with patch('pathlib.Path.exists', return_value=True):
        doc_id, success = await agent.ingest_document(
            "/path/to/invoice.pdf",
            "vendor@example.com",
            "Invoice INV-001"
        )
        
        assert success is True
        assert doc_id.startswith("doc-")


@pytest.mark.asyncio
async def test_ingestion_agent_file_not_found():
    """Test ingestion with non-existent file."""
    agent = IngestionAgent()
    
    with patch('pathlib.Path.exists', return_value=False):
        doc_id, success = await agent.ingest_document(
            "/path/to/missing.pdf",
            "vendor@example.com",
            "Invoice"
        )
        
        assert success is False
        assert doc_id == ""


@pytest.mark.asyncio
async def test_ingestion_agent_unsupported_format():
    """Test ingestion with unsupported file format."""
    agent = IngestionAgent()
    
    with patch('pathlib.Path.exists', return_value=True), \
         patch('pathlib.Path.suffix', ".txt"):
        doc_id, success = await agent.ingest_document(
            "/path/to/document.txt",
            "vendor@example.com",
            "Invoice"
        )
        
        assert success is False


@pytest.mark.asyncio
async def test_classification_agent_standard_invoice():
    """Test classification of standard invoice."""
    mock_llm = AsyncMock()
    mock_llm.classify_document = AsyncMock(return_value={
        "document_type": "standard_invoice",
        "confidence": 0.95,
        "reason": "Contains invoice details"
    })
    
    agent = ClassificationAgent(mock_llm)
    doc_type, confidence, success = await agent.classify_document("Invoice content")
    
    assert success is True
    assert doc_type == DocumentType.STANDARD_INVOICE
    assert confidence == 0.95


@pytest.mark.asyncio
async def test_classification_agent_unknown():
    """Test classification fallback to unknown."""
    mock_llm = AsyncMock()
    mock_llm.classify_document = AsyncMock(side_effect=Exception("LLM error"))
    
    agent = ClassificationAgent(mock_llm)
    doc_type, confidence, success = await agent.classify_document("Content")
    
    assert success is False
    assert doc_type == DocumentType.UNKNOWN


@pytest.mark.asyncio
async def test_extraction_agent_valid_data():
    """Test extraction of valid invoice data."""
    mock_llm = AsyncMock()
    mock_llm.extract_invoice_fields = AsyncMock(return_value={
        "document_type": "standard_invoice",
        "vendor_name": "Acme Corp",
        "invoice_number": "INV-001",
        "invoice_date": "2024-01-15",
        "line_items": [{"description": "Service", "quantity": 1, "amount": 1000}],
        "total_amount": 1000
    })
    
    agent = ExtractionAgent(mock_llm)
    invoice_data, success = await agent.extract_invoice_data("Invoice content")
    
    assert success is True
    assert invoice_data is not None
    assert invoice_data.vendor_name == "Acme Corp"
    assert invoice_data.total_amount == 1000


@pytest.mark.asyncio
async def test_extraction_agent_missing_fields():
    """Test extraction with missing fields."""
    mock_llm = AsyncMock()
    mock_llm.extract_invoice_fields = AsyncMock(return_value={
        "document_type": None,
        "vendor_name": None,
        "invoice_number": None,
        "invoice_date": None,
        "line_items": [],
        "total_amount": None
    })
    
    agent = ExtractionAgent(mock_llm)
    invoice_data, success = await agent.extract_invoice_data("Content")
    
    assert success is True
    assert invoice_data.vendor_name == "Unknown Vendor"


@pytest.mark.asyncio
async def test_extraction_agent_preserves_classification_hint():
    """Test extraction keeps the upstream document type."""
    mock_llm = AsyncMock()
    mock_llm.extract_invoice_fields = AsyncMock(return_value={
        "document_type": "standard_invoice",
        "vendor_name": "Acme Corp",
        "invoice_number": "INV-001",
        "invoice_date": "2024-01-15",
        "line_items": [{"description": "Service", "quantity": 1, "amount": 1000}],
        "total_amount": 1000
    })

    agent = ExtractionAgent(mock_llm)
    invoice_data, success = await agent.extract_invoice_data("Content", document_type="unknown")

    assert success is True
    assert invoice_data.document_type == DocumentType.UNKNOWN


@pytest.mark.asyncio
async def test_validation_agent_valid_invoice():
    """Test validation of valid invoice."""
    invoice_data = InvoiceData(
        document_type=DocumentType.STANDARD_INVOICE,
        vendor_name="Acme Corp",
        invoice_number="INV-001",
        invoice_date="2024-01-15",
        line_items=[LineItem(description="Service", quantity=1, amount=1000)],
        total_amount=1000
    )
    
    agent = ValidationAgent()
    result, success = await agent.validate_invoice(invoice_data)
    
    assert success is True
    assert result.is_valid is True


@pytest.mark.asyncio
async def test_validation_agent_missing_amount():
    """Test validation with missing/zero amount."""
    invoice_data = InvoiceData(
        document_type=DocumentType.STANDARD_INVOICE,
        vendor_name="Acme Corp",
        invoice_number="INV-001",
        invoice_date="2024-01-15",
        line_items=[LineItem(description="Service", quantity=1, amount=100)],
        total_amount=0
    )
    
    agent = ValidationAgent()
    result, success = await agent.validate_invoice(invoice_data)
    
    assert success is False
    assert not result.is_valid
    assert any("greater than 0" in err for err in result.errors)


@pytest.mark.asyncio
async def test_validation_agent_no_line_items():
    """Test validation with no line items."""
    invoice_data = InvoiceData(
        document_type=DocumentType.STANDARD_INVOICE,
        vendor_name="Acme Corp",
        invoice_number="INV-001",
        invoice_date="2024-01-15",
        line_items=[],
        total_amount=1000
    )
    
    agent = ValidationAgent()
    result, success = await agent.validate_invoice(invoice_data)
    
    assert success is False
    assert any("line items" in err.lower() for err in result.errors)

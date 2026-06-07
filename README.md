# Invoice Intelligence Agent

A production-ready, multi-agent AI system for intelligent invoice processing using FastAPI, OpenAI, and advanced document parsing.

## Reviewer Quick Start

If you are reviewing the project, use this minimal path:

```bash
git clone https://github.com/Darshojha/Invoice_agent.git
cd Invoice_agent
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
python -m uvicorn app.main:app --reload
```

Open:
- Dashboard: `http://localhost:8000/`
- API docs: `http://localhost:8000/docs`

If you want to test OCR or extraction, upload one of the sample files in `sample_invoices/` through the dashboard.

## Features

✅ **8-Agent Workflow**: Specialized agents for each processing stage
✅ **Multi-Format Support**: PDF, PNG, JPG, JPEG
✅ **OCR Capability**: Pytesseract integration for image text extraction
✅ **LLM-Powered**: OpenAI GPT-3.5 for classification and field extraction
✅ **Smart Routing**: Route documents based on type and amount
✅ **Structured Validation**: Pydantic models for data validation
✅ **Graceful Degradation**: Partial success with human review fallback
✅ **Comprehensive Logging**: Audit, acknowledgement, and notification logs
✅ **Async/Await**: High-performance async FastAPI endpoints
✅ **Retry Logic**: Tenacity-based retry mechanism with exponential backoff
✅ **JSON Repair**: Auto-repair for malformed LLM JSON responses
✅ **Unit Tests**: Comprehensive pytest test suite
✅ **OpenAPI Docs**: Auto-generated API documentation

## Workflow

```
Input Document
    ↓
[IngestionAgent] → Receive & validate
    ↓
[ParsingAgent] → Extract text (PDF/OCR)
    ↓
[ClassificationAgent] → Classify document type (LLM)
    ↓
[ExtractionAgent] → Extract structured fields (LLM)
    ↓
[ValidationAgent] → Validate with Pydantic
    ↓
[RoutingAgent] → Route based on type/amount
    ↓
[AcknowledgementAgent] → Generate acknowledgement
    ↓
[AuditAgent] → Log audit entry
    ↓
Output (CSV/Slack/Human Review)
```

## System Architecture

```
app/
├── main.py                          # FastAPI application
├── agents/
│   ├── ingestion_agent.py          # Document reception
│   ├── parsing_agent.py            # Text extraction
│   ├── classification_agent.py      # Document type classification
│   ├── extraction_agent.py          # Field extraction
│   ├── validation_agent.py          # Data validation
│   ├── routing_agent.py             # Intelligent routing
│   ├── acknowledgement_agent.py      # Acknowledgement generation
│   └── audit_agent.py               # Audit logging
├── services/
│   ├── llm_service.py              # OpenAI integration
│   ├── file_parsing_service.py      # PDF/OCR parsing
│   ├── logging_service.py           # Structured JSON logging
│   └── slack_service.py             # Slack notifications
├── schemas/
│   └── __init__.py                 # Pydantic models
└── utils/
    └── __init__.py
logs/
├── audit_log.json                   # All document processing audit
├── acknowledgement_log.json          # Acknowledgements sent
├── human_review_log.json             # Documents needing review
├── notification_log.json             # Failed notifications
└── invoices.csv                      # Processed invoices
tests/
├── test_agents.py                   # Agent unit tests
└── test_services.py                 # Service unit tests
```

## Installation

### 1. Prerequisites

- Python 3.9+
- Tesseract OCR (for image processing)
  - **Windows**: Download from https://github.com/UB-Mannheim/tesseract/wiki
  - **macOS**: `brew install tesseract`
  - **Linux**: `sudo apt-get install tesseract-ocr`

### 2. Clone and Setup

```bash
cd Invoice_Processing_Agent

# Create virtual environment
python -m venv venv

# Activate virtual environment
# On Windows:
venv\Scripts\activate
# On macOS/Linux:
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt
```

### 3. Environment Configuration

Copy the example configuration:

```bash
cp .env.example .env
```

Edit `.env` with your settings:

```env
OPENAI_API_KEY=sk-your-openai-api-key
SLACK_WEBHOOK_URL=https://hooks.slack.com/services/YOUR/WEBHOOK/URL
TESSERACT_PATH=/usr/bin/tesseract  # or C:\Program Files\Tesseract-OCR\tesseract.exe on Windows
HIGH_AMOUNT_THRESHOLD=50000
LOG_LEVEL=INFO
```

## Usage

### Start the Server

```bash
python -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

The application will be available at `http://localhost:8000`

### API Documentation

- **Interactive API Docs**: http://localhost:8000/docs
- **Alternative API Docs**: http://localhost:8000/redoc

### Process an Invoice

```bash
curl -X POST "http://localhost:8000/api/process-invoice" \
  -H "Content-Type: application/json" \
  -d '{
    "sender": "vendor@example.com",
    "subject": "Invoice INV-2024-001",
    "attachment_path": "/path/to/invoice.pdf"
  }'
```

### Health Check

```bash
curl http://localhost:8000/health
```

## API Endpoints

### POST /api/process-invoice

Process an invoice through the complete workflow.

**Request:**
```json
{
  "sender": "vendor@example.com",
  "subject": "Invoice INV-001",
  "attachment_path": "/path/to/invoice.pdf"
}
```

**Response (Success):**
```json
{
  "status": "success",
  "document_id": "doc-20240115123045-a1b2c3d4",
  "message": "Invoice INV-001 received and processed successfully. Total amount: $5,000.00.",
  "invoice_data": {
    "document_type": "standard_invoice",
    "vendor_name": "Acme Corp",
    "invoice_number": "INV-001",
    "invoice_date": "2024-01-15",
    "line_items": [
      {
        "description": "Professional Services",
        "quantity": 10.0,
        "amount": 500.0
      }
    ],
    "total_amount": 5000.0
  },
  "route": "invoices_csv",
  "timestamp": "2024-01-15T10:30:45.123456"
}
```

**Response (Partial/Failed):**
```json
{
  "status": "partial",
  "document_id": "doc-20240115123045-a1b2c3d4",
  "message": "Invoice processed with warnings.",
  "route": "human_review",
  "error_reason": "Validation warnings: Vendor name is missing or unknown",
  "timestamp": "2024-01-15T10:30:45.123456"
}
```

### GET /health

Health check endpoint.

**Response:**
```json
{
  "status": "healthy",
  "service": "Invoice Intelligence Agent",
  "timestamp": "2024-01-15T10:30:45.123456"
}
```

## Document Processing Rules

### Classification Labels
- **standard_invoice**: Regular invoice document
- **credit_note**: Credit/return document
- **unknown**: Unrecognized document type

### Routing Rules

| Condition | Route | Destination |
|-----------|-------|-------------|
| document_type == "unknown" | human_review | `human_review_log.json` |
| total_amount > 50000 | slack_notification | Slack webhook + CSV |
| total_amount <= 50000 | invoices_csv | `invoices.csv` |
| Validation errors | human_review | `human_review_log.json` |
| Extraction fails | human_review | `human_review_log.json` |

### Processing Status

- **success**: Document fully processed and validated
- **partial**: Document processed with warnings or non-critical errors
- **failed**: Document could not be processed

## Output Files

### logs/audit_log.json
Complete audit trail for all documents:
```json
[
  {
    "document_id": "doc-001",
    "status": "success",
    "route": "invoices_csv",
    "reason": "Successfully processed and routed",
    "timestamp": "2024-01-15T10:30:45.123456"
  }
]
```

### logs/acknowledgement_log.json
Acknowledgement messages sent:
```json
[
  {
    "document_id": "doc-001",
    "message": "Invoice INV-001 received and processed successfully.",
    "status": "success",
    "vendor_name": "Acme Corp",
    "invoice_number": "INV-001",
    "timestamp": "2024-01-15T10:30:45.123456"
  }
]
```

### logs/human_review_log.json
Documents requiring human review:
```json
[
  {
    "document_id": "doc-001",
    "reason": "Document type unknown",
    "vendor_name": "Unknown",
    "timestamp": "2024-01-15T10:30:45.123456"
  }
]
```

### logs/invoices.csv
Processed invoices in CSV format:
```
document_id,vendor_name,invoice_number,invoice_date,total_amount,line_item_count,timestamp
doc-001,Acme Corp,INV-001,2024-01-15,5000.0,1,2024-01-15T10:30:45.123456
```

## Error Handling

### JSON Repair
- Automatic repair of malformed LLM JSON responses
- Removes markdown formatting (```json, ```)
- Handles common formatting issues

### Retry Strategy
- **Max Retries**: 3 attempts with exponential backoff
- **Backoff**: 2s → 4s → 8s
- Applied to LLM calls and Slack notifications

### Graceful Degradation
- Missing fields: Marked as "partial" with human review
- Extraction failures: Route to human review, not silent drop
- Slack failures: Logged, document still processed
- OCR failures: Attempt direct text extraction

## Configuration

### Environment Variables

```env
# Required
OPENAI_API_KEY=sk-...                           # OpenAI API key

# Optional
SLACK_WEBHOOK_URL=https://hooks.slack.com/...  # Slack notifications
TESSERACT_PATH=/usr/bin/tesseract              # Tesseract OCR path
HIGH_AMOUNT_THRESHOLD=50000                     # High-value threshold
LOG_LEVEL=INFO                                  # Logging level
APP_DEBUG=False                                 # Debug mode
```

## Testing

### Run All Tests
```bash
pytest
```

### Run Specific Test File
```bash
pytest tests/test_agents.py
```

### Run with Coverage
```bash
pytest --cov=app --cov-report=html
```

### Run Async Tests Only
```bash
pytest -m asyncio
```

## Performance Considerations

- **Async Processing**: All I/O operations are async
- **Streaming**: Large PDFs are processed page-by-page
- **Caching**: No LLM request caching (consider Redis for production)
- **Timeout**: API timeout set to 60 seconds
- **Concurrency**: Can handle multiple concurrent requests

## Security Considerations

- ✅ API keys stored in environment variables
- ✅ No secrets in logs or responses
- ✅ Input validation with Pydantic
- ✅ Error messages don't expose system details
- ⚠️ Add authentication (JWT, OAuth) for production
- ⚠️ Add rate limiting for production
- ⚠️ Add request signing for webhook verification

## Production Deployment

### Recommended Stack
- **API Server**: Gunicorn with Uvicorn workers
- **Reverse Proxy**: Nginx or HAProxy
- **Database**: PostgreSQL for audit logs
- **Cache**: Redis for request caching
- **Message Queue**: Celery for async tasks
- **Monitoring**: Prometheus + Grafana
- **Logging**: ELK Stack or CloudWatch

### Production Startup
```bash
gunicorn app.main:app \
  --workers 4 \
  --worker-class uvicorn.workers.UvicornWorker \
  --bind 0.0.0.0:8000 \
  --access-logfile - \
  --error-logfile -
```

### Docker Deployment

```dockerfile
FROM python:3.11-slim

RUN apt-get update && apt-get install -y tesseract-ocr && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .
CMD ["gunicorn", "app.main:app", "--workers", "4", "--worker-class", "uvicorn.workers.UvicornWorker"]
```

## Troubleshooting

### "ModuleNotFoundError: No module named 'app'"
Make sure you're running from the project root directory and have the virtual environment activated.

### "pytesseract.pytesseract.TesseractNotFoundError"
Install Tesseract OCR. See Prerequisites section.

### "OpenAI API error: 401 Unauthorized"
Check that OPENAI_API_KEY is set correctly in `.env`

### "No text extracted from PDF"
- Check file is valid PDF
- Try alternative: use OCR on scanned PDF (ensure PDF_OCR_ENABLED=True)

### High Memory Usage
- Process large PDFs in chunks
- Consider implementing request queue with Celery
- Set ulimit on Docker/systemd

## Roadmap

- [ ] Database persistence (PostgreSQL)
- [ ] Request queue (Celery)
- [ ] Enhanced OCR preprocessing
- [ ] Multi-language support
- [ ] Invoice template learning
- [ ] Vendor deduplication
- [ ] Duplicate detection
- [ ] Batch processing API
- [ ] Webhook callbacks
- [ ] Admin dashboard
- [ ] Cost optimization (LLM caching)

## Contributing

1. Create feature branch: `git checkout -b feature/description`
2. Make changes and commit: `git commit -am 'Add feature'`
3. Push to branch: `git push origin feature/description`
4. Submit Pull Request

## License

Proprietary - Confidential

## Support

For issues or questions:
1. Check logs in `logs/` directory
2. Review `human_review_log.json` for processing failures
3. Check OpenAI API status: https://status.openai.com

---

**Built with ❤️ using FastAPI, OpenAI, and Python**

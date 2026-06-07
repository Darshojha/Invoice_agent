# Quick Start Guide - Invoice Intelligence Agent

## 🚀 5-Minute Setup

### 1. Install Dependencies
```bash
pip install -r requirements.txt
```

### 2. Configure Environment
```bash
cp .env.example .env

# Edit .env and add your OpenAI API key:
# OPENAI_API_KEY=sk-your-key-here
```

### 3. Start Server
```bash
python run.py
```

### 4. Test API
```bash
# Health check
curl http://localhost:8000/health

# View API docs
open http://localhost:8000/docs
```

## 📋 Project Overview

This is a **production-ready multi-agent AI system** that processes invoices through an 8-stage workflow:

```
Input → Parse → Classify → Extract → Validate → Route → Acknowledge → Audit
```

### Key Features
✅ **FastAPI** - Async endpoints with OpenAPI documentation  
✅ **OpenAI GPT** - Document classification & field extraction  
✅ **OCR** - PDF and image text extraction  
✅ **Smart Routing** - Route by document type and amount  
✅ **Validation** - Pydantic-based data validation  
✅ **Audit Logging** - Complete audit trail  
✅ **Error Handling** - Graceful degradation, retry logic  
✅ **Unit Tests** - 10+ test cases  

## 📁 Project Structure

```
Invoice_Processing_Agent/
├── app/
│   ├── main.py                 # FastAPI application
│   ├── agents/                 # 8 specialized agents
│   ├── services/               # LLM, file parsing, logging, Slack
│   └── schemas/                # Pydantic models
├── tests/                      # Unit & integration tests
├── logs/                       # JSON logs and CSV output
├── requirements.txt            # Dependencies
├── README.md                   # Full documentation
├── DEPLOYMENT.md               # Production deployment
└── SAMPLE_DATA.md              # Example data
```

## 🧪 Running Tests

```bash
# Run all tests
pytest

# Run specific test file
pytest tests/test_agents.py

# Run with verbose output
pytest -v

# Run with coverage
pytest --cov=app --cov-report=html
```

## 📊 Supported Document Types

| Type | Route | Destination |
|------|-------|-------------|
| Standard Invoice | CSV | `logs/invoices.csv` |
| Credit Note | CSV | `logs/invoices.csv` |
| High-Value (>$50K) | Slack + CSV | Slack + CSV |
| Unknown | Human Review | `logs/human_review_log.json` |
| Error | Failed | `logs/audit_log.json` |

## 🔌 API Endpoints

### POST /api/process-invoice
Process an invoice through the workflow.

**Example:**
```bash
curl -X POST "http://localhost:8000/api/process-invoice" \
  -H "Content-Type: application/json" \
  -d '{
    "sender": "vendor@example.com",
    "subject": "Invoice INV-2024-001",
    "attachment_path": "/path/to/invoice.pdf"
  }'
```

**Response:**
```json
{
  "status": "success",
  "document_id": "doc-20240115123045-a1b2c3d4",
  "message": "Invoice INV-2024-001 received and processed successfully.",
  "invoice_data": {
    "document_type": "standard_invoice",
    "vendor_name": "Acme Corp",
    "invoice_number": "INV-2024-001",
    "invoice_date": "2024-01-15",
    "line_items": [{"description": "Service", "quantity": 10, "amount": 5000}],
    "total_amount": 5000
  },
  "route": "invoices_csv",
  "timestamp": "2024-01-15T12:30:45.123456"
}
```

### GET /health
Health check endpoint.

## 🔧 Agents (8 Total)

1. **IngestionAgent** - Receive documents from webhook
2. **ParsingAgent** - Extract text from PDF/images
3. **ClassificationAgent** - Classify document type (LLM)
4. **ExtractionAgent** - Extract structured fields (LLM)
5. **ValidationAgent** - Validate with Pydantic
6. **RoutingAgent** - Route based on type/amount
7. **AcknowledgementAgent** - Generate acknowledgements
8. **AuditAgent** - Log audit entries

## 📝 Output Files

### logs/audit_log.json
```json
[
  {
    "document_id": "doc-001",
    "status": "success",
    "route": "invoices_csv",
    "reason": "Successfully processed",
    "timestamp": "2024-01-15T10:30:45"
  }
]
```

### logs/invoices.csv
```
document_id,vendor_name,invoice_number,invoice_date,total_amount,line_item_count,timestamp
doc-001,Acme Corp,INV-001,2024-01-15,5000.0,1,2024-01-15T10:30:45
```

### logs/human_review_log.json
```json
[
  {
    "document_id": "doc-002",
    "reason": "Document type unknown",
    "vendor_name": "Unknown",
    "timestamp": "2024-01-15T10:31:00"
  }
]
```

## ⚙️ Configuration

Edit `.env`:

```env
# Required
OPENAI_API_KEY=sk-your-key

# Optional
SLACK_WEBHOOK_URL=https://hooks.slack.com/...
TESSERACT_PATH=/usr/bin/tesseract
HIGH_AMOUNT_THRESHOLD=50000
LOG_LEVEL=INFO
```

## 🐛 Troubleshooting

### "OPENAI_API_KEY not set"
```bash
# Check .env file
cat .env

# Make sure OPENAI_API_KEY is set:
OPENAI_API_KEY=sk-...
```

### "TesseractNotFoundError"
Install Tesseract:
- **Windows**: Download from https://github.com/UB-Mannheim/tesseract/wiki
- **Mac**: `brew install tesseract`
- **Linux**: `sudo apt-get install tesseract-ocr`

### Tests failing
```bash
# Make sure pytest is installed
pip install pytest pytest-asyncio pytest-mock

# Run specific test
pytest tests/test_agents.py::test_classification_agent_standard_invoice -v
```

## 📈 Performance

- **Async processing**: All I/O is async
- **Concurrent requests**: Handles multiple invoices simultaneously
- **Retry logic**: 3 attempts with exponential backoff
- **JSON repair**: Auto-fixes malformed LLM responses
- **Graceful degradation**: Partial success routing

## 🔐 Security

✅ API keys stored in environment variables  
✅ Input validation with Pydantic  
✅ No secrets in logs or responses  
⚠️ Add authentication for production  
⚠️ Add rate limiting for production  

## 📚 Full Documentation

- **README.md** - Complete feature guide
- **DEPLOYMENT.md** - Production deployment options
- **SAMPLE_DATA.md** - Example invoice data
- **API Docs** - http://localhost:8000/docs

## 🚀 Production Deployment

### Docker
```bash
docker build -t invoice-agent:1.0 .
docker run -p 8000:8000 -e OPENAI_API_KEY=sk-... invoice-agent:1.0
```

### Kubernetes
```bash
kubectl apply -f deployment.yaml
```

### AWS/Azure
See DEPLOYMENT.md for full guides

## 📞 Support

1. Check logs: `tail -f logs/audit_log.json`
2. Review failed docs: `cat logs/human_review_log.json`
3. Check OpenAI status: https://status.openai.com
4. Read full docs: See README.md

---

**Ready to process invoices?** Start the server with `python run.py` and visit http://localhost:8000/docs!

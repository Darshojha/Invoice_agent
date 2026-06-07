"""Main FastAPI application for the invoice processor."""
import importlib.util
import logging
import os
from contextlib import asynccontextmanager
from datetime import datetime
from pathlib import Path
from tempfile import NamedTemporaryFile

from fastapi import FastAPI, File, Form, HTTPException, UploadFile, status as http_status
from fastapi.responses import HTMLResponse, JSONResponse
from dotenv import load_dotenv

from app.agents.acknowledgement_agent import AcknowledgementAgent
from app.agents.audit_agent import AuditAgent
from app.agents.classification_agent import ClassificationAgent
from app.agents.extraction_agent import ExtractionAgent
from app.agents.ingestion_agent import IngestionAgent
from app.agents.parsing_agent import ParsingAgent
from app.agents.routing_agent import RoutingAgent
from app.agents.validation_agent import ValidationAgent
from app.schemas import ProcessInvoiceRequest, ProcessInvoiceResponse, ProcessingStatus
from app.services.dashboard_service import DashboardService
from app.services.file_parsing_service import FileParsingService
from app.services.llm_service import LLMService
from app.services.logging_service import LoggingService, StorageService
from app.services.slack_service import SlackService

load_dotenv()

logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO"),
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)

services = {}
agents = {}
PROJECT_ROOT = Path(__file__).resolve().parent.parent
DASHBOARD_TEMPLATE_PATH = Path(__file__).resolve().parent / "templates" / "dashboard.html"
HAS_MULTIPART = importlib.util.find_spec("multipart") is not None


def render_dashboard_page() -> str:
    """Load the dashboard HTML from disk."""
    if DASHBOARD_TEMPLATE_PATH.exists():
        return DASHBOARD_TEMPLATE_PATH.read_text(encoding="utf-8")

    return """<!doctype html>
<html lang="en">
<head><meta charset="utf-8"><title>Invoice Dashboard</title></head>
<body><h1>Dashboard template is missing.</h1></body>
    </html>"""


def summarize_raw_text(text: str, max_chars: int = 1200) -> str:
    """Trim raw extracted text for dashboard review."""
    compact = " ".join(text.split())
    return compact[:max_chars]


def ensure_runtime() -> None:
    """Initialize services and agents lazily for test clients and direct use."""
    if services and agents:
        return

    api_key = os.getenv("OPENAI_API_KEY")
    base_url = os.getenv("OPENAI_BASE_URL")
    if not base_url and api_key and api_key.startswith("sk-or-v1"):
        base_url = "https://openrouter.ai/api/v1"

    services["llm"] = LLMService(
        api_key,
        base_url=base_url,
        model=os.getenv("OPENAI_MODEL"),
    )
    services["file_parser"] = FileParsingService(
        tesseract_path=os.getenv("TESSERACT_PATH")
    )
    services["logging"] = LoggingService(logs_dir="logs")
    services["storage"] = StorageService(logs_dir="logs")
    services["slack"] = SlackService(
        webhook_url=os.getenv("SLACK_WEBHOOK_URL")
    )
    services["dashboard"] = DashboardService(logs_dir="logs")

    agents["ingestion"] = IngestionAgent()
    agents["parsing"] = ParsingAgent(services["file_parser"])
    agents["classification"] = ClassificationAgent(services["llm"])
    agents["extraction"] = ExtractionAgent(services["llm"])
    agents["validation"] = ValidationAgent()
    agents["routing"] = RoutingAgent(
        services["logging"],
        services["slack"],
        high_amount_threshold=float(os.getenv("HIGH_AMOUNT_THRESHOLD", "50000")),
    )
    agents["acknowledgement"] = AcknowledgementAgent(services["logging"])
    agents["audit"] = AuditAgent(services["logging"])


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application startup and shutdown context."""
    logger.info("Initializing invoice processor...")
    ensure_runtime()

    logger.info("Invoice processor initialized successfully")
    yield
    logger.info("Shutting down invoice processor...")


app = FastAPI(
    title="Invoice Intelligence Agent",
    description="Practical invoice processing dashboard with API and browser UI",
    version="1.1.0",
    lifespan=lifespan,
)


@app.get("/", response_class=HTMLResponse, tags=["UI"])
async def dashboard() -> HTMLResponse:
    """Serve the lightweight dashboard."""
    return HTMLResponse(render_dashboard_page())


@app.get("/health", tags=["Health"])
async def health_check() -> dict:
    """Health check endpoint."""
    return {
        "status": "healthy",
        "service": "Invoice Intelligence Agent",
        "timestamp": datetime.utcnow().isoformat(),
    }


@app.get("/api/dashboard/summary", tags=["Dashboard"])
async def dashboard_summary() -> dict:
    """Return counts and recent totals for the dashboard."""
    ensure_runtime()
    return services["dashboard"].load_summary()


@app.get("/api/dashboard/activity", tags=["Dashboard"])
async def dashboard_activity(limit: int = 8) -> dict:
    """Return recent audit and review activity."""
    ensure_runtime()
    return {"items": services["dashboard"].recent_activity(limit=limit)}


async def process_invoice_document(
    sender: str,
    subject: str,
    attachment_path: str,
) -> ProcessInvoiceResponse:
    """Run the end-to-end invoice workflow for a file path."""
    ensure_runtime()
    document_id = ""
    processing_status = ProcessingStatus.FAILED
    invoice_data = None
    route = "error"
    error_reason = ""

    try:
        logger.info("Processing invoice from %s", sender)
        document_id, ingest_success = await agents["ingestion"].ingest_document(
            attachment_path,
            sender,
            subject,
        )

        if not ingest_success:
            error_reason = "Failed to ingest document"
            await agents["audit"].create_audit_entry(
                document_id or "unknown",
                processing_status,
                route,
                error_reason,
            )
            raise HTTPException(
                status_code=http_status.HTTP_400_BAD_REQUEST,
                detail=error_reason,
            )

        logger.info("Parsing document %s", document_id)
        text, parse_success = await agents["parsing"].parse_document(attachment_path)

        if not parse_success:
            error_reason = "Failed to extract text from document"
            processing_status = ProcessingStatus.FAILED
            await agents["acknowledgement"].generate_acknowledgement(
                document_id,
                None,
                processing_status.value,
            )
            await agents["audit"].create_audit_entry(
                document_id,
                processing_status,
                route,
                error_reason,
            )
            raise HTTPException(
                status_code=http_status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=error_reason,
            )

        logger.info("Classifying document %s", document_id)
        doc_type, confidence, classify_success = await agents["classification"].classify_document(text)
        doc_type_str = doc_type.value if classify_success else "unknown"
        logger.info(
            "Classification result for %s: %s (confidence %.2f)",
            document_id,
            doc_type_str,
            confidence,
        )

        logger.info("Extracting fields from document %s", document_id)
        invoice_data, extract_success = await agents["extraction"].extract_invoice_data(
            text,
            document_type=doc_type_str,
        )

        services["logging"].log_extraction_review(
            {
                "document_id": document_id,
                "classification": {
                    "document_type": doc_type_str,
                    "confidence": confidence,
                    "success": classify_success,
                },
                "raw_text_excerpt": summarize_raw_text(text),
                "extracted_fields": invoice_data.model_dump(mode="json") if invoice_data else None,
                "extraction_status": "success" if extract_success and invoice_data else "failed",
                "summary": (
                    f"{invoice_data.vendor_name if invoice_data else 'Unknown Vendor'} | "
                    f"{invoice_data.invoice_number if invoice_data else 'N/A'} | "
                    f"${invoice_data.total_amount:,.2f}" if invoice_data else "Extraction failed"
                ),
            }
        )

        if not extract_success or invoice_data is None:
            error_reason = "Failed to extract invoice fields"
            processing_status = ProcessingStatus.PARTIAL
            route = "human_review"
            await agents["acknowledgement"].generate_acknowledgement(
                document_id,
                None,
                processing_status.value,
            )
            services["logging"].log_human_review(
                {
                    "document_id": document_id,
                    "reason": "Extraction failed",
                }
            )
            await agents["audit"].create_audit_entry(
                document_id,
                processing_status,
                route,
                error_reason,
            )
            return ProcessInvoiceResponse(
                status=processing_status,
                document_id=document_id,
                message=error_reason,
                route=route,
                error_reason=error_reason,
                timestamp=datetime.utcnow(),
            )

        logger.info("Validating invoice %s", document_id)
        validation_result, validation_success = await agents["validation"].validate_invoice(invoice_data)

        if not validation_success:
            processing_status = ProcessingStatus.PARTIAL
            error_reason = f"Validation errors: {', '.join(validation_result.errors)}"
            route = "human_review"
            services["logging"].log_human_review(
                {
                    "document_id": document_id,
                    "reason": error_reason,
                    "vendor_name": invoice_data.vendor_name if invoice_data else "N/A",
                }
            )
        else:
            processing_status = ProcessingStatus.SUCCESS

            logger.info("Routing document %s", document_id)
            route, route_success = await agents["routing"].route_document(document_id, invoice_data)
            if not route_success:
                error_reason = "Routing failed"
                processing_status = ProcessingStatus.PARTIAL

            if processing_status == ProcessingStatus.SUCCESS and route == "invoices_csv":
                services["storage"].save_to_csv(
                    {
                        "document_id": document_id,
                        "vendor_name": invoice_data.vendor_name,
                        "invoice_number": invoice_data.invoice_number,
                        "invoice_date": invoice_data.invoice_date,
                        "total_amount": invoice_data.total_amount,
                        "line_items": invoice_data.line_items,
                        "timestamp": datetime.utcnow().isoformat(),
                    }
                )

        message, ack_success = await agents["acknowledgement"].generate_acknowledgement(
            document_id,
            invoice_data,
            processing_status.value,
        )
        if not ack_success or not message:
            message = f"Document {document_id} processed."

        audit_reason = error_reason or "Document processed successfully"
        await agents["audit"].create_audit_entry(
            document_id,
            processing_status,
            route,
            audit_reason,
        )

        logger.info(
            "Invoice processing complete: %s | status=%s | route=%s",
            document_id,
            processing_status.value,
            route,
        )

        return ProcessInvoiceResponse(
            status=processing_status,
            document_id=document_id,
            message=message,
            invoice_data=invoice_data,
            route=route,
            error_reason=error_reason if processing_status != ProcessingStatus.SUCCESS else None,
            timestamp=datetime.utcnow(),
        )

    except HTTPException:
        raise
    except Exception as exc:
        logger.error("Unexpected error processing invoice: %s", exc, exc_info=True)
        error_reason = f"Unexpected error: {exc}"

        if document_id:
            await agents["audit"].create_audit_entry(
                document_id,
                ProcessingStatus.FAILED,
                "error",
                error_reason,
            )

        raise HTTPException(
            status_code=http_status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=error_reason,
        )


@app.post(
    "/api/process-invoice",
    response_model=ProcessInvoiceResponse,
    tags=["Invoice Processing"],
    summary="Process an invoice",
    description="Process invoice document through the complete workflow",
)
async def process_invoice(request: ProcessInvoiceRequest) -> ProcessInvoiceResponse:
    """Process invoice submitted by path."""
    return await process_invoice_document(
        sender=request.sender,
        subject=request.subject,
        attachment_path=request.attachment_path,
    )


if HAS_MULTIPART:

    @app.post(
        "/api/upload-and-process",
        response_model=ProcessInvoiceResponse,
        tags=["Invoice Processing"],
        summary="Upload and process an invoice",
        description="Upload a file directly from the browser and process it through the workflow",
    )
    async def upload_and_process(
        file: UploadFile = File(...),
        sender: str = Form(...),
        subject: str = Form(...),
    ) -> ProcessInvoiceResponse:
        """Accept a browser upload, store it temporarily, then process it."""
        suffix = Path(file.filename or "").suffix.lower()
        if suffix not in {".pdf", ".png", ".jpg", ".jpeg"}:
            raise HTTPException(
                status_code=http_status.HTTP_400_BAD_REQUEST,
                detail="Unsupported file type. Use PDF, PNG, JPG, or JPEG.",
            )

        with NamedTemporaryFile(delete=False, suffix=suffix) as temp_file:
            temp_path = Path(temp_file.name)
            temp_file.write(await file.read())

        try:
            return await process_invoice_document(
                sender=sender,
                subject=subject,
                attachment_path=str(temp_path),
            )
        finally:
            if temp_path.exists():
                temp_path.unlink()
else:

    @app.post(
        "/api/upload-and-process",
        tags=["Invoice Processing"],
        summary="Upload and process an invoice",
        description="File upload support is disabled until python-multipart is installed",
    )
    async def upload_and_process() -> None:
        """Return a clear error when multipart support is unavailable."""
        raise HTTPException(
            status_code=http_status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="File uploads require python-multipart. Install dependencies and restart the app.",
        )


@app.exception_handler(Exception)
async def global_exception_handler(request, exc):
    """Global exception handler."""
    logger.error("Unhandled exception: %s", exc, exc_info=True)
    return JSONResponse(
        status_code=http_status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={
            "detail": "Internal server error",
            "type": type(exc).__name__,
        },
    )


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        app,
        host="0.0.0.0",
        port=8000,
        log_level="info",
    )

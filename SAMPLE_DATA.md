"""Sample invoice data for testing (can be created as actual files in production)."""

# This file serves as documentation for sample invoice processing

SAMPLE_INVOICE_TEXT = """
INVOICE

Acme Corporation
123 Business Ave
New York, NY 10001
Tel: (555) 123-4567
Email: billing@acmecorp.com

Invoice Number: INV-2024-001
Invoice Date: January 15, 2024
Due Date: February 15, 2024

Bill To:
Tech Solutions Inc.
456 Innovation Drive
San Francisco, CA 94102

Item Description                    Qty    Unit Price    Amount
Professional Consulting Services    10     $500.00      $5,000.00
Software License (Annual)           1      $2,000.00    $2,000.00
Support & Maintenance               3      $500.00      $1,500.00

                                                Subtotal: $8,500.00
                                                Tax (10%): $850.00
                                         ________________________
                                         TOTAL DUE: $9,350.00

Payment Terms: Net 30
Bank Details: Acme Bank, Account: 123456789

Thank you for your business!
"""

SAMPLE_CREDIT_NOTE_TEXT = """
CREDIT NOTE

Acme Corporation
123 Business Ave
New York, NY 10001

Credit Note Number: CN-2024-001
Date: January 20, 2024
Original Invoice: INV-2024-001

Bill To:
Tech Solutions Inc.
456 Innovation Drive
San Francisco, CA 94102

Item Description                    Qty    Unit Price    Amount
Return - Software License           1      -$2,000.00   -$2,000.00

                                                Subtotal: -$2,000.00
                                                Tax (10%): -$200.00
                                         ________________________
                                         TOTAL CREDIT: -$2,200.00

This credit note adjusts invoice INV-2024-001.
"""

SAMPLE_API_REQUEST = {
    "sender": "vendor@acmecorp.com",
    "subject": "Invoice INV-2024-001 for Tech Solutions Inc",
    "attachment_path": "/path/to/invoice.pdf"
}

SAMPLE_API_RESPONSE = {
    "status": "success",
    "document_id": "doc-20240115123045-a1b2c3d4",
    "message": "Invoice INV-2024-001 received and processed successfully. Total amount: $9,350.00.",
    "invoice_data": {
        "document_type": "standard_invoice",
        "vendor_name": "Acme Corporation",
        "invoice_number": "INV-2024-001",
        "invoice_date": "2024-01-15",
        "line_items": [
            {
                "description": "Professional Consulting Services",
                "quantity": 10,
                "amount": 5000.0
            },
            {
                "description": "Software License (Annual)",
                "quantity": 1,
                "amount": 2000.0
            },
            {
                "description": "Support & Maintenance",
                "quantity": 3,
                "amount": 1500.0
            }
        ],
        "total_amount": 9350.0
    },
    "route": "invoices_csv",
    "timestamp": "2024-01-15T12:30:45.123456"
}

# Testing scenarios:
# 1. Valid PDF invoice → CSV storage
# 2. Unknown document → Human review
# 3. High-value invoice ($75,000+) → Slack + CSV
# 4. Malformed data → Partial status + human review
# 5. Unreadable file → Failed status + human review

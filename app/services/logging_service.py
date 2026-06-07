"""Logging and storage services."""
import json
import logging
from datetime import datetime
from pathlib import Path
from typing import Any, Dict
import csv

logger = logging.getLogger(__name__)


class LoggingService:
    """Service for structured logging."""

    def __init__(self, logs_dir: str = "logs"):
        """Initialize logging service.
        
        Args:
            logs_dir: Directory to store logs
        """
        self.logs_dir = Path(logs_dir)
        self.logs_dir.mkdir(exist_ok=True)

    def log_audit(self, audit_data: Dict[str, Any]) -> None:
        """Log audit entry to JSON file.
        
        Args:
            audit_data: Audit log entry
        """
        audit_file = self.logs_dir / "audit_log.json"
        
        audit_entry = {
            **audit_data,
            "timestamp": audit_data.get("timestamp", datetime.utcnow().isoformat())
        }
        
        try:
            logs = []
            if audit_file.exists():
                with open(audit_file, 'r') as f:
                    logs = json.load(f)
            
            logs.append(audit_entry)
            
            with open(audit_file, 'w') as f:
                json.dump(logs, f, indent=2, default=str)
            
            logger.info(f"Audit logged: {audit_entry['document_id']}")
        except Exception as e:
            logger.error(f"Failed to log audit: {str(e)}")

    def log_acknowledgement(self, ack_data: Dict[str, Any]) -> None:
        """Log acknowledgement message to JSON file.
        
        Args:
            ack_data: Acknowledgement entry
        """
        ack_file = self.logs_dir / "acknowledgement_log.json"
        
        ack_entry = {
            **ack_data,
            "timestamp": ack_data.get("timestamp", datetime.utcnow().isoformat())
        }
        
        try:
            logs = []
            if ack_file.exists():
                with open(ack_file, 'r') as f:
                    logs = json.load(f)
            
            logs.append(ack_entry)
            
            with open(ack_file, 'w') as f:
                json.dump(logs, f, indent=2, default=str)
            
            logger.info(f"Acknowledgement logged: {ack_entry['document_id']}")
        except Exception as e:
            logger.error(f"Failed to log acknowledgement: {str(e)}")

    def log_human_review(self, review_data: Dict[str, Any]) -> None:
        """Log entry to human review queue.
        
        Args:
            review_data: Review queue entry
        """
        review_file = self.logs_dir / "human_review_log.json"
        document_id = review_data.get("document_id")
        reason = str(review_data.get("reason", "Human review required")).strip()

        review_entry = {
            **review_data,
            "timestamp": review_data.get("timestamp", datetime.utcnow().isoformat())
        }
        
        try:
            logs = []
            if review_file.exists():
                with open(review_file, 'r') as f:
                    logs = json.load(f)

            updated = False
            if document_id:
                for index, existing in enumerate(logs):
                    if isinstance(existing, dict) and existing.get("document_id") == document_id:
                        existing_reason = str(existing.get("reason", "")).strip()
                        if existing_reason and existing_reason != reason:
                            merged_reason = existing_reason
                            if reason not in existing_reason:
                                merged_reason = f"{existing_reason}; {reason}"
                            review_entry["reason"] = merged_reason
                        else:
                            review_entry["reason"] = existing_reason or reason
                        logs[index] = review_entry
                        updated = True
                        break

            if not updated:
                logs.append(review_entry)
            
            with open(review_file, 'w') as f:
                json.dump(logs, f, indent=2, default=str)
            
            logger.warning(f"Human review queued: {review_entry['document_id']}")
        except Exception as e:
            logger.error(f"Failed to log human review: {str(e)}")

    def log_notification_failure(self, failure_data: Dict[str, Any]) -> None:
        """Log notification delivery failure.
        
        Args:
            failure_data: Failure entry
        """
        notif_file = self.logs_dir / "notification_log.json"
        document_id = failure_data.get("document_id")
        reason = str(failure_data.get("reason", "Notification failed")).strip()

        failure_entry = {
            **failure_data,
            "timestamp": failure_data.get("timestamp", datetime.utcnow().isoformat())
        }
        
        try:
            logs = []
            if notif_file.exists():
                with open(notif_file, 'r') as f:
                    logs = json.load(f)

            updated = False
            if document_id:
                for index, existing in enumerate(logs):
                    if isinstance(existing, dict) and existing.get("document_id") == document_id:
                        existing_reason = str(existing.get("reason", "")).strip()
                        if existing_reason and existing_reason != reason:
                            merged_reason = existing_reason
                            if reason not in existing_reason:
                                merged_reason = f"{existing_reason}; {reason}"
                            failure_entry["reason"] = merged_reason
                        else:
                            failure_entry["reason"] = existing_reason or reason
                        logs[index] = failure_entry
                        updated = True
                        break

            if not updated:
                logs.append(failure_entry)
            
            with open(notif_file, 'w') as f:
                json.dump(logs, f, indent=2, default=str)
            
            logger.error(f"Notification failure logged: {failure_entry.get('reason', 'Unknown')}")
        except Exception as e:
            logger.error(f"Failed to log notification failure: {str(e)}")

    def log_extraction_review(self, review_data: Dict[str, Any]) -> None:
        """Log a structured extraction review snapshot.

        Args:
            review_data: Structured extraction review payload
        """
        review_file = self.logs_dir / "extraction_review_log.json"
        review_entry = {
            **review_data,
            "timestamp": review_data.get("timestamp", datetime.utcnow().isoformat()),
        }

        try:
            logs = []
            if review_file.exists():
                with open(review_file, "r", encoding="utf-8") as f:
                    logs = json.load(f)
                if not isinstance(logs, list):
                    logs = []

            logs.append(review_entry)

            with open(review_file, "w", encoding="utf-8") as f:
                json.dump(logs, f, indent=2, default=str)

            logger.info(f"Extraction review logged: {review_entry.get('document_id', 'unknown')}")
        except Exception as e:
            logger.error(f"Failed to log extraction review: {str(e)}")


class StorageService:
    """Service for invoice storage."""

    def __init__(self, logs_dir: str = "logs"):
        """Initialize storage service.
        
        Args:
            logs_dir: Directory for storage files
        """
        self.logs_dir = Path(logs_dir)
        self.logs_dir.mkdir(exist_ok=True)

    def save_to_csv(self, invoice_data: Dict[str, Any]) -> None:
        """Save invoice to CSV file.
        
        Args:
            invoice_data: Invoice data to save
        """
        csv_file = self.logs_dir / "invoices.csv"
        
        try:
            # Flatten invoice data for CSV
            row = {
                "document_id": invoice_data.get("document_id"),
                "vendor_name": invoice_data.get("vendor_name"),
                "invoice_number": invoice_data.get("invoice_number"),
                "invoice_date": invoice_data.get("invoice_date"),
                "total_amount": invoice_data.get("total_amount"),
                "line_item_count": len(invoice_data.get("line_items", [])),
                "timestamp": invoice_data.get("timestamp", datetime.utcnow().isoformat())
            }
            
            file_exists = csv_file.exists()
            
            with open(csv_file, 'a', newline='') as f:
                writer = csv.DictWriter(f, fieldnames=row.keys())
                if not file_exists:
                    writer.writeheader()
                writer.writerow(row)
            
            logger.info(f"Invoice saved to CSV: {invoice_data['document_id']}")
        except Exception as e:
            logger.error(f"Failed to save to CSV: {str(e)}")
            raise

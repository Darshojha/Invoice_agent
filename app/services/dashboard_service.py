"""Dashboard data helpers for logs and activity."""
import csv
import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List


class DashboardService:
    """Read log files and turn them into dashboard-friendly data."""

    def __init__(self, logs_dir: str = "logs"):
        self.logs_dir = Path(logs_dir)
        self.logs_dir.mkdir(exist_ok=True)

    def load_summary(self) -> Dict[str, Any]:
        """Build a compact overview for the dashboard."""
        audits = self._read_json_list("audit_log.json")
        reviews = self._read_json_list("human_review_log.json")
        notifications = self._read_json_list("notification_log.json")
        acknowledgements = self._read_json_list("acknowledgement_log.json")
        extraction_reviews = self._read_json_list("extraction_review_log.json")
        invoices = self._read_csv_rows("invoices.csv")

        status_counter = Counter(
            str(entry.get("status", "unknown")).lower() for entry in audits
        )
        route_counter = Counter(
            str(entry.get("route", "unknown")).lower() for entry in audits
        )

        amounts: List[float] = []
        for row in invoices:
            try:
                amounts.append(float(row.get("total_amount", 0) or 0))
            except (TypeError, ValueError):
                continue

        latest_audit = self._latest_entry(audits)
        latest_review = self._latest_entry(reviews)
        latest_extraction = self._latest_entry(extraction_reviews)

        return {
            "counts": {
                "processed": len(audits),
                "success": status_counter.get("success", 0),
                "partial": status_counter.get("partial", 0),
                "failed": status_counter.get("failed", 0),
                "human_review": self._unique_document_count(reviews),
                "notifications": self._unique_document_count(notifications),
                "acknowledgements": self._unique_document_count(acknowledgements),
                "extraction_reviews": self._unique_document_count(extraction_reviews),
            },
            "routes": dict(route_counter),
            "route_breakdown": dict(route_counter),
            "financials": {
                "total_amount": round(sum(amounts), 2),
                "average_amount": round(sum(amounts) / len(amounts), 2) if amounts else 0,
                "high_value_count": self._unique_document_count(notifications),
            },
            "latest": {
                "audit": latest_audit,
                "human_review": latest_review,
                "extraction_review": latest_extraction,
            },
        }

    def recent_activity(self, limit: int = 8) -> List[Dict[str, Any]]:
        """Merge logs into a single recent activity feed."""
        activity: List[Dict[str, Any]] = []

        for entry in self._read_json_list("audit_log.json"):
            activity.append(
                {
                    "kind": "audit",
                    "title": f"{entry.get('document_id', 'unknown')} processed",
                    "detail": f"{entry.get('status', 'unknown')} via {entry.get('route', 'unknown')}",
                    "timestamp": entry.get("timestamp"),
                    "status": entry.get("status", "unknown"),
                }
            )

        for entry in self._read_json_list("human_review_log.json"):
            activity.append(
                {
                    "kind": "review",
                    "title": f"Review queued for {entry.get('document_id', 'unknown')}",
                    "detail": entry.get("reason", "Needs attention"),
                    "timestamp": entry.get("timestamp"),
                    "status": "review",
                }
            )

        for entry in self._read_json_list("extraction_review_log.json"):
            activity.append(
                {
                    "kind": "extraction",
                    "title": f"Extraction reviewed for {entry.get('document_id', 'unknown')}",
                    "detail": entry.get("summary", "Structured extraction snapshot captured"),
                    "timestamp": entry.get("timestamp"),
                    "status": "review",
                }
            )

        for entry in self._read_json_list("notification_log.json"):
            activity.append(
                {
                    "kind": "alert",
                    "title": f"Notification issue for {entry.get('document_id', 'unknown')}",
                    "detail": entry.get("reason", "Notification logged"),
                    "timestamp": entry.get("timestamp"),
                    "status": "alert",
                }
            )

        activity.sort(key=self._activity_sort_key, reverse=True)
        return activity[:limit]

    def _read_json_list(self, filename: str) -> List[Dict[str, Any]]:
        file_path = self.logs_dir / filename
        if not file_path.exists():
            return []

        try:
            with file_path.open("r", encoding="utf-8") as handle:
                data = json.load(handle)
            if isinstance(data, list):
                return [entry for entry in data if isinstance(entry, dict)]
        except Exception:
            return []
        return []

    def _read_csv_rows(self, filename: str) -> List[Dict[str, Any]]:
        file_path = self.logs_dir / filename
        if not file_path.exists():
            return []

        try:
            with file_path.open("r", encoding="utf-8", newline="") as handle:
                reader = csv.DictReader(handle)
                return [row for row in reader]
        except Exception:
            return []

    def _latest_entry(self, entries: List[Dict[str, Any]]) -> Dict[str, Any]:
        if not entries:
            return {}
        return max(entries, key=self._activity_sort_key)

    def _unique_document_count(self, entries: List[Dict[str, Any]]) -> int:
        document_ids = {
            str(entry.get("document_id", "")).strip()
            for entry in entries
            if isinstance(entry, dict) and str(entry.get("document_id", "")).strip()
        }
        return len(document_ids)

    def _activity_sort_key(self, entry: Dict[str, Any]) -> datetime:
        value = entry.get("timestamp")
        if isinstance(value, datetime):
            return value if value.tzinfo else value.replace(tzinfo=timezone.utc)
        if isinstance(value, str):
            try:
                parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
                return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)
            except ValueError:
                return datetime.min.replace(tzinfo=timezone.utc)
        return datetime.min.replace(tzinfo=timezone.utc)

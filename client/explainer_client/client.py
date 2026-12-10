from dataclasses import dataclass
from datetime import datetime
from typing import Any, List, Optional

import requests

DEFAULT_URL = "http://127.0.0.1:8000"


def parse_time(value: Optional[str]) -> Optional[datetime]:
    return datetime.fromisoformat(value) if value else None


@dataclass
class Status:
    uid: str
    status: str
    filename: str
    timestamp: datetime
    finish_time: Optional[datetime]
    error: Optional[str]
    explanation: Optional[Any]

    @classmethod
    def from_json(cls, data: dict) -> "Status":
        return cls(
            uid=data["uid"],
            status=data["status"],
            filename=data["filename"],
            timestamp=parse_time(data["timestamp"]),
            finish_time=parse_time(data.get("finish_time")),
            error=data.get("error"),
            explanation=data.get("explanation"),
        )

    def is_done(self) -> bool:
        return self.status == "done"

    def is_failed(self) -> bool:
        return self.status == "failed"

    def is_pending(self) -> bool:
        return self.status in ("pending", "processing")


@dataclass
class HistoryItem:
    uid: str
    filename: str
    timestamp: datetime
    finish_time: Optional[datetime]
    status: str


class ExplainerClient:
    """A small Python client for the Gemini Explainer Web API."""

    def __init__(self, base_url: str = DEFAULT_URL):
        self.base_url = base_url.rstrip("/")

    def _get(self, path: str, **params) -> Any:
        response = requests.get(f"{self.base_url}{path}", params=params or None)
        response.raise_for_status()
        return response.json()

    def upload(self, path: str, email: Optional[str] = None) -> str:
        """Upload a presentation (optionally with an email) and return its UID.
        Raises requests.HTTPError on an error response."""
        data = {"email": email} if email else None
        with open(path, "rb") as file:
            response = requests.post(f"{self.base_url}/upload", files={"file": file}, data=data)
        response.raise_for_status()
        return response.json()["uid"]

    def status(self, uid: str) -> Status:
        """Return the status of an upload by its UID. Raises requests.HTTPError if not found."""
        return Status.from_json(self._get(f"/status/{uid}"))

    def status_by_filename(self, email: str, filename: str) -> Status:
        """Return the status of the latest upload with this filename by this user."""
        return Status.from_json(self._get("/status", email=email, filename=filename))

    def history(self, email: str) -> List[HistoryItem]:
        """Return a summary of all the uploads of a user, newest first."""
        return [
            HistoryItem(
                uid=item["uid"],
                filename=item["filename"],
                timestamp=parse_time(item["timestamp"]),
                finish_time=parse_time(item["finish_time"]),
                status=item["status"],
            )
            for item in self._get("/history", email=email)
        ]

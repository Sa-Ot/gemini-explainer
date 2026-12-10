from dataclasses import dataclass
from datetime import datetime
from typing import Any, Optional

import requests

DEFAULT_URL = "http://127.0.0.1:8000"


@dataclass
class Status:
    status: str
    filename: str
    timestamp: datetime
    explanation: Optional[Any]

    def is_done(self) -> bool:
        return self.status == "done"

    def is_pending(self) -> bool:
        return self.status == "pending"


class ExplainerClient:
    """A small Python client for the Gemini Explainer Web API."""

    def __init__(self, base_url: str = DEFAULT_URL):
        self.base_url = base_url.rstrip("/")

    def upload(self, path: str) -> str:
        """Upload a presentation and return its UID. Raises requests.HTTPError on an error response."""
        with open(path, "rb") as file:
            response = requests.post(f"{self.base_url}/upload", files={"file": file})
        response.raise_for_status()
        return response.json()["uid"]

    def status(self, uid: str) -> Status:
        """Return the status of an upload. Raises requests.HTTPError if the UID is not found."""
        response = requests.get(f"{self.base_url}/status/{uid}")
        response.raise_for_status()
        data = response.json()
        return Status(
            status=data["status"],
            filename=data["filename"],
            timestamp=datetime.fromisoformat(data["timestamp"]),
            explanation=data["explanation"],
        )

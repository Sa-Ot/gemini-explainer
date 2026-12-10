import subprocess
import sys
import time
import uuid
from pathlib import Path

import pytest
import requests

PROJECT_DIR = Path(__file__).parent.parent
sys.path.insert(0, str(PROJECT_DIR / "client"))
from explainer_client import ExplainerClient  # noqa: E402

WEB_API = PROJECT_DIR / "web_api" / "app.py"
EXPLAINER = PROJECT_DIR / "explainer" / "service.py"
UPLOADS_DIR = PROJECT_DIR / "data" / "uploads"
DEMO_PPTX = Path(__file__).parent / "demo.pptx"
DONE_TIMEOUT_SECONDS = 120


def wait_for_api(client: ExplainerClient) -> None:
    for _ in range(50):
        try:
            requests.get(f"{client.base_url}/status/check")
            return
        except requests.ConnectionError:
            time.sleep(0.2)
    raise RuntimeError("Web API did not start")


@pytest.fixture(scope="module")
def client():
    web_api = subprocess.Popen([sys.executable, str(WEB_API)])
    explainer = subprocess.Popen([sys.executable, str(EXPLAINER), "--interval", "2"])
    client = ExplainerClient()
    try:
        wait_for_api(client)
        yield client
    finally:
        web_api.terminate()
        explainer.terminate()
        web_api.wait()
        explainer.wait()


def test_upload_returns_uid(client):
    uid = client.upload(str(DEMO_PPTX))
    assert uuid.UUID(uid)


def test_upload_saves_file_with_timestamp_and_uid(client):
    uid = client.upload(str(DEMO_PPTX))
    saved = list(UPLOADS_DIR.glob(f"*_{uid}_demo.pptx"))
    assert len(saved) == 1
    timestamp = saved[0].name.split("_")[0]
    assert len(timestamp) == len("20260101-120000")


def test_status_is_pending_right_after_upload(client):
    uid = client.upload(str(DEMO_PPTX))
    status = client.status(uid)
    assert status.is_pending()
    assert status.filename == "demo.pptx"
    assert status.explanation is None


def test_unknown_uid_raises(client):
    with pytest.raises(requests.HTTPError):
        client.status(str(uuid.uuid4()))


def test_upload_is_explained_end_to_end(client):
    uid = client.upload(str(DEMO_PPTX))
    deadline = time.time() + DONE_TIMEOUT_SECONDS
    status = client.status(uid)
    while not status.is_done() and time.time() < deadline:
        time.sleep(2)
        status = client.status(uid)
    assert status.is_done()
    assert isinstance(status.explanation, list)
    assert [item["slide"] for item in status.explanation] == [1, 2, 4]

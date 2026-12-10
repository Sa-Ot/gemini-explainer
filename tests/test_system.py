import subprocess
import sys
import time
import uuid
from pathlib import Path

import pytest
import requests

PROJECT_DIR = Path(__file__).parent.parent
sys.path.insert(0, str(PROJECT_DIR))
sys.path.insert(0, str(PROJECT_DIR / "client"))
from db import Session, Upload, User  # noqa: E402
from explainer_client import ExplainerClient  # noqa: E402

WEB_API = PROJECT_DIR / "web_api" / "app.py"
EXPLAINER = PROJECT_DIR / "explainer" / "service.py"
DEMO_PPTX = Path(__file__).parent / "demo.pptx"
DONE_TIMEOUT_SECONDS = 120


def new_email() -> str:
    return f"student-{uuid.uuid4().hex[:8]}@example.com"


def wait_for_api(client: ExplainerClient) -> None:
    for _ in range(50):
        try:
            requests.get(f"{client.base_url}/status/check")
            return
        except requests.ConnectionError:
            time.sleep(0.2)
    raise RuntimeError("Web API did not start")


def wait_until_finished(client: ExplainerClient, uid: str):
    deadline = time.time() + DONE_TIMEOUT_SECONDS
    status = client.status(uid)
    while status.is_pending() and time.time() < deadline:
        time.sleep(2)
        status = client.status(uid)
    return status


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


def test_anonymous_upload_returns_uid_and_has_no_user(client):
    uid = client.upload(str(DEMO_PPTX))
    with Session() as session:
        upload = session.query(Upload).filter_by(uid=uuid.UUID(uid)).one()
        assert upload.user is None
        assert upload.upload_path.exists()
        assert upload.upload_path.name == f"{uid}.pptx"


def test_status_is_pending_right_after_upload(client):
    status = client.status(client.upload(str(DEMO_PPTX)))
    assert status.is_pending()
    assert status.filename == "demo.pptx"
    assert status.explanation is None
    assert status.finish_time is None


def test_upload_with_email_creates_user(client):
    email = new_email()
    client.upload(str(DEMO_PPTX), email=email)
    with Session() as session:
        user = session.query(User).filter_by(email=email).one()
        assert len(user.uploads) == 1


def test_invalid_email_is_rejected(client):
    with pytest.raises(requests.HTTPError):
        client.upload(str(DEMO_PPTX), email="not-an-email")


def test_unknown_uid_raises(client):
    with pytest.raises(requests.HTTPError):
        client.status(str(uuid.uuid4()))


def test_status_by_email_and_filename_returns_latest_upload(client):
    email = new_email()
    client.upload(str(DEMO_PPTX), email=email)
    latest_uid = client.upload(str(DEMO_PPTX), email=email)
    assert client.status_by_filename(email, "demo.pptx").uid == latest_uid


def test_upload_is_explained_end_to_end(client):
    email = new_email()
    uid = client.upload(str(DEMO_PPTX), email=email)
    status = wait_until_finished(client, uid)
    assert status.is_done()
    assert status.finish_time is not None
    assert [item["slide"] for item in status.explanation] == [1, 2, 4]
    history = client.history(email)
    assert [item.uid for item in history] == [uid]
    assert history[0].status == "done"


def test_deleting_a_user_deletes_their_uploads():
    with Session() as session:
        user = User(email=new_email(), uploads=[Upload(filename="a.pptx", status="done"), Upload(filename="b.pptx", status="failed")])
        session.add(user)
        session.commit()
        upload_ids = [upload.id for upload in user.uploads]
        session.delete(user)
        session.commit()
        assert session.query(Upload).filter(Upload.id.in_(upload_ids)).count() == 0

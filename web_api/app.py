import json
import logging
import sys
import uuid
from logging.handlers import TimedRotatingFileHandler
from pathlib import Path
from typing import Optional

from email_validator import EmailNotValidError, validate_email
from flask import Flask, jsonify, request
from sqlalchemy import select
from werkzeug.utils import secure_filename

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from db import Session, Upload, User  # noqa: E402

LOGS_DIR = PROJECT_ROOT / "logs" / "web_api"
PORT = 8000

app = Flask(__name__)


def setup_logging() -> None:
    """Write the Flask (werkzeug) logs to a daily log file, keeping the last 5 days."""
    LOGS_DIR.mkdir(parents=True, exist_ok=True)
    handler = TimedRotatingFileHandler(LOGS_DIR / "web_api.log", when="midnight", backupCount=5)
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
    for name in ("werkzeug", app.logger.name):
        logging.getLogger(name).addHandler(handler)
    app.logger.setLevel(logging.INFO)


def error(message: str, code: int):
    return jsonify({"error": message}), code


def normalize_email(email: str) -> str:
    """Validate the email format and return it normalized. Raises EmailNotValidError if invalid."""
    return validate_email(email, check_deliverability=False).normalized


def parse_uid(uid: str) -> Optional[uuid.UUID]:
    try:
        return uuid.UUID(uid)
    except ValueError:
        return None


def get_or_create_user(session, email: str) -> User:
    user = session.scalar(select(User).where(User.email == email))
    if user is None:
        user = User(email=email)
        session.add(user)
    return user


def upload_to_json(upload: Upload) -> dict:
    explanation = None
    if upload.status == "done" and upload.output_path.exists():
        explanation = json.loads(upload.output_path.read_text(encoding="utf-8"))
    return {
        "uid": str(upload.uid),
        "status": upload.status,
        "filename": upload.filename,
        "timestamp": upload.upload_time.isoformat(),
        "finish_time": upload.finish_time.isoformat() if upload.finish_time else None,
        "error": upload.error_message,
        "explanation": explanation,
    }


@app.post("/upload")
def upload():
    file = request.files.get("file")
    if file is None or not file.filename:
        return error("no file was attached", 400)
    email = request.form.get("email")
    with Session() as session:
        new_upload = Upload(filename=secure_filename(file.filename))
        if email:
            try:
                new_upload.user = get_or_create_user(session, normalize_email(email))
            except EmailNotValidError as invalid:
                return error(f"invalid email: {invalid}", 400)
        session.add(new_upload)
        session.flush()
        new_upload.upload_path.parent.mkdir(parents=True, exist_ok=True)
        file.save(new_upload.upload_path)
        session.commit()
        app.logger.info("Received upload %s (%s) from %s", new_upload.uid, new_upload.filename, email or "anonymous")
        return jsonify({"uid": str(new_upload.uid)})


@app.get("/status/<uid>")
def status_by_uid(uid: str):
    parsed = parse_uid(uid)
    with Session() as session:
        found = session.scalar(select(Upload).where(Upload.uid == parsed)) if parsed else None
        if found is None:
            return error("upload not found", 404)
        return jsonify(upload_to_json(found))


@app.get("/status")
def status_by_filename():
    if "uid" in request.args:
        return status_by_uid(request.args["uid"])
    email, filename = request.args.get("email"), request.args.get("filename")
    if not email or not filename:
        return error("send either a uid, or an email and a filename", 400)
    try:
        email = normalize_email(email)
    except EmailNotValidError as invalid:
        return error(f"invalid email: {invalid}", 400)
    with Session() as session:
        latest = session.scalar(
            select(Upload)
            .join(User)
            .where(User.email == email, Upload.filename == secure_filename(filename))
            .order_by(Upload.upload_time.desc(), Upload.id.desc())
            .limit(1)
        )
        if latest is None:
            return error("upload not found", 404)
        return jsonify(upload_to_json(latest))


@app.get("/history")
def history():
    email = request.args.get("email")
    if not email:
        return error("an email is required", 400)
    try:
        email = normalize_email(email)
    except EmailNotValidError as invalid:
        return error(f"invalid email: {invalid}", 400)
    with Session() as session:
        user = session.scalar(select(User).where(User.email == email))
        if user is None:
            return error("user not found", 404)
        uploads = sorted(user.uploads, key=lambda item: item.upload_time, reverse=True)
        return jsonify([
            {
                "uid": str(item.uid),
                "filename": item.filename,
                "timestamp": item.upload_time.isoformat(),
                "finish_time": item.finish_time.isoformat() if item.finish_time else None,
                "status": item.status,
            }
            for item in uploads
        ])


if __name__ == "__main__":
    setup_logging()
    app.run(port=PORT)

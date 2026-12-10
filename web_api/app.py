import json
import logging
import uuid
from datetime import datetime
from logging.handlers import TimedRotatingFileHandler
from pathlib import Path

from flask import Flask, jsonify, request
from werkzeug.utils import secure_filename

PROJECT_ROOT = Path(__file__).resolve().parent.parent
UPLOADS_DIR = PROJECT_ROOT / "data" / "uploads"
OUTPUTS_DIR = PROJECT_ROOT / "data" / "outputs"
LOGS_DIR = PROJECT_ROOT / "logs" / "web_api"
TIMESTAMP_FORMAT = "%Y%m%d-%H%M%S"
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


def find_upload(uid: str):
    """Return the uploaded file of the given UID, or None if there is no such upload."""
    matches = list(UPLOADS_DIR.glob(f"*_{uid}_*"))
    return matches[0] if matches else None


def is_valid_uid(uid: str) -> bool:
    try:
        uuid.UUID(uid)
        return True
    except ValueError:
        return False


@app.post("/upload")
def upload():
    file = request.files.get("file")
    if file is None or not file.filename:
        return jsonify({"error": "no file was attached"}), 400
    uid = str(uuid.uuid4())
    timestamp = datetime.now().strftime(TIMESTAMP_FORMAT)
    UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
    file.save(UPLOADS_DIR / f"{timestamp}_{uid}_{secure_filename(file.filename)}")
    app.logger.info("Received upload %s (%s)", uid, file.filename)
    return jsonify({"uid": uid})


@app.get("/status/<uid>")
def status(uid: str):
    upload_path = find_upload(uid) if is_valid_uid(uid) else None
    if upload_path is None:
        return jsonify({"status": "not found", "filename": None, "timestamp": None, "explanation": None}), 404
    timestamp, _, filename = upload_path.name.split("_", 2)
    output_path = OUTPUTS_DIR / f"{uid}.json"
    done = output_path.exists()
    return jsonify({
        "status": "done" if done else "pending",
        "filename": filename,
        "timestamp": datetime.strptime(timestamp, TIMESTAMP_FORMAT).isoformat(),
        "explanation": json.loads(output_path.read_text(encoding="utf-8")) if done else None,
    })


if __name__ == "__main__":
    setup_logging()
    app.run(port=PORT)

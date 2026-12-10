import argparse
import asyncio
import json
import logging
import sys
import time
from logging.handlers import TimedRotatingFileHandler
from pathlib import Path

from sqlalchemy import select

from gemini_client import DEFAULT_MODEL
from main import explain_presentation

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from db import Session, Status, Upload  # noqa: E402

LOGS_DIR = PROJECT_ROOT / "logs" / "explainer"

logger = logging.getLogger("explainer")


def setup_logging() -> None:
    """Log to the console and to a daily log file, keeping the last 5 days."""
    LOGS_DIR.mkdir(parents=True, exist_ok=True)
    formatter = logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s")
    file_handler = TimedRotatingFileHandler(LOGS_DIR / "explainer.log", when="midnight", backupCount=5)
    console_handler = logging.StreamHandler()
    for handler in (file_handler, console_handler):
        handler.setFormatter(formatter)
        logging.getLogger().addHandler(handler)
    logging.getLogger().setLevel(logging.INFO)
    logging.getLogger("httpx").setLevel(logging.WARNING)


def find_pending_uploads() -> list:
    """Return the pending uploads from the DB, oldest first."""
    with Session() as session:
        return list(session.scalars(
            select(Upload).where(Upload.status == Status.PENDING).order_by(Upload.upload_time, Upload.id)
        ))


def update_upload(upload: Upload) -> None:
    with Session() as session:
        session.merge(upload)
        session.commit()


def write_output(upload: Upload, explanations: list) -> None:
    """Write the output atomically, so the Web API never reads a half-written file."""
    upload.output_path.parent.mkdir(parents=True, exist_ok=True)
    temp_path = upload.output_path.with_suffix(".tmp")
    temp_path.write_text(json.dumps(explanations, indent=2, ensure_ascii=False), encoding="utf-8")
    temp_path.replace(upload.output_path)


def process_upload(upload: Upload, model: str, timeout: float, concurrency: int) -> None:
    """Explain one upload, save its output file and keep its status in the DB up to date."""
    logger.info("Processing upload %s (%s)", upload.uid, upload.filename)
    upload.mark_processing()
    update_upload(upload)
    start = time.perf_counter()
    try:
        explanations = asyncio.run(explain_presentation(upload.upload_path, model, timeout, concurrency))
        write_output(upload, explanations)
        upload.mark_done()
        failed = sum(1 for item in explanations if "error" in item)
        if failed:
            upload.error_message = f"{failed} of {len(explanations)} slides failed, see the explanation for details"
        logger.info("Finished upload %s: %s slides, %s failed, %.1f seconds",
                    upload.uid, len(explanations), failed, time.perf_counter() - start)
    except Exception as error:
        upload.mark_failed(str(error))
        logger.exception("Upload %s failed: %s", upload.uid, error)
    update_upload(upload)


def run_forever(interval: float, model: str, timeout: float, concurrency: int) -> None:
    logger.info("Explainer started, checking the DB for pending uploads every %s seconds", interval)
    while True:
        for upload in find_pending_uploads():
            process_upload(upload, model, timeout, concurrency)
        time.sleep(interval)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Explainer service: explains every pending upload in the DB.")
    parser.add_argument("--interval", type=float, default=10, help="seconds to sleep between checks (default: 10)")
    parser.add_argument("--model", default=DEFAULT_MODEL, help=f"Gemini model name (default: {DEFAULT_MODEL})")
    parser.add_argument("--timeout", type=float, default=60, help="timeout per request in seconds (default: 60)")
    parser.add_argument("--concurrency", type=int, default=5, help="max requests at the same time (default: 5)")
    return parser.parse_args()


if __name__ == "__main__":
    setup_logging()
    args = parse_args()
    run_forever(args.interval, args.model, args.timeout, args.concurrency)

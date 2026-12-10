import argparse
import asyncio
import json
import logging
import time
from logging.handlers import TimedRotatingFileHandler
from pathlib import Path

from gemini_client import DEFAULT_MODEL
from main import explain_presentation

PROJECT_ROOT = Path(__file__).resolve().parent.parent
UPLOADS_DIR = PROJECT_ROOT / "data" / "uploads"
OUTPUTS_DIR = PROJECT_ROOT / "data" / "outputs"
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


def uid_of(upload: Path) -> str:
    """Upload filenames look like '<timestamp>_<uid>_<original filename>'."""
    return upload.name.split("_", 2)[1]


def output_path(uid: str) -> Path:
    return OUTPUTS_DIR / f"{uid}.json"


def find_new_uploads() -> list[Path]:
    """Return the uploads that do not have an output file yet, oldest first."""
    uploads = sorted(path for path in UPLOADS_DIR.glob("*_*_*") if path.is_file())
    return [upload for upload in uploads if not output_path(uid_of(upload)).exists()]


def write_output(uid: str, content) -> None:
    """Write the output atomically, so the Web API never reads a half-written file."""
    temp_path = output_path(uid).with_suffix(".tmp")
    temp_path.write_text(json.dumps(content, indent=2, ensure_ascii=False), encoding="utf-8")
    temp_path.replace(output_path(uid))


def process_upload(upload: Path, model: str, timeout: float, concurrency: int) -> None:
    """Explain one uploaded presentation and save the result in the outputs folder."""
    uid = uid_of(upload)
    original_name = upload.name.split("_", 2)[2]
    logger.info("Processing upload %s (%s)", uid, original_name)
    start = time.perf_counter()
    try:
        explanations = asyncio.run(explain_presentation(upload, model, timeout, concurrency))
        failed = sum(1 for item in explanations if "error" in item)
        write_output(uid, explanations)
        logger.info("Finished upload %s: %s slides, %s failed, %.1f seconds",
                    uid, len(explanations), failed, time.perf_counter() - start)
    except Exception as error:
        write_output(uid, {"error": str(error)})
        logger.exception("Upload %s failed: %s", uid, error)


def run_forever(interval: float, model: str, timeout: float, concurrency: int) -> None:
    UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
    OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)
    logger.info("Explainer started, watching %s every %s seconds", UPLOADS_DIR, interval)
    while True:
        for upload in find_new_uploads():
            process_upload(upload, model, timeout, concurrency)
        time.sleep(interval)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Explainer service: explains every new upload in the uploads folder.")
    parser.add_argument("--interval", type=float, default=10, help="seconds to sleep between scans (default: 10)")
    parser.add_argument("--model", default=DEFAULT_MODEL, help=f"Gemini model name (default: {DEFAULT_MODEL})")
    parser.add_argument("--timeout", type=float, default=60, help="timeout per request in seconds (default: 60)")
    parser.add_argument("--concurrency", type=int, default=5, help="max requests at the same time (default: 5)")
    return parser.parse_args()


if __name__ == "__main__":
    setup_logging()
    args = parse_args()
    run_forever(args.interval, args.model, args.timeout, args.concurrency)

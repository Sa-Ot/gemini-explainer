"""Create the database tables. Run with --reset to start from a clean database."""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from db import DB_PATH, init_db  # noqa: E402

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Create the Gemini Explainer database.")
    parser.add_argument("--reset", action="store_true", help="drop all tables first (deletes all data!)")
    args = parser.parse_args()
    init_db(reset=args.reset)
    print(f"Database ready at {DB_PATH}")

# Gemini Explainer

Explains PowerPoint presentations slide by slide using Google's Gemini model.

The system has three separate components, plus a shared data layer:

- **Web API** (`web_api/`) - a Flask server. Users upload presentations and check their status.
- **Explainer** (`explainer/`) - runs forever, finds pending uploads in the DB, explains them with Gemini
  (all slides concurrently with `asyncio`) and saves the output JSON.
- **Python client** (`client/`) - a small package for talking to the Web API from Python.
- **DB** (`db/`) - the SQLite database file, the SQLAlchemy ORM models (`User`, `Upload`) and the engine.
  Importing `db` connects to `db/explainer.db` (always the same file, from wherever the code runs)
  and creates the tables if needed.

Uploaded files are saved as `data/uploads/<uid>.pptx` and outputs as `data/outputs/<uid>.json`.
All the other details (filename, user, upload time, status, finish time, errors) live in the DB.
Logs are written to `logs/web_api/` and `logs/explainer/` (a new file every day, 5 days kept).

## Data model

- `User`: `id`, `email` (unique, not null), `uploads` (deleting a user deletes their uploads)
- `Upload`: `id`, `uid`, `filename`, `upload_time`, `finish_time`, `status`, `error_message`, `user_id`, `user`
- Upload statuses: `pending` -> `processing` -> `done` / `failed`.
  `finish_time` is set when an upload is done or failed, and `error_message` explains failures.

## Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
pip install --editable client
python3 db/init_db.py            # add --reset for a clean database
export GEMINI_API_KEY="your-api-key"
```

## Running

In two separate terminals:

```bash
python3 web_api/app.py          # Web API on http://127.0.0.1:8000
python3 explainer/service.py    # Explainer, checks the DB every 10 seconds
```

## Web API

- `POST /upload` with a file field named `file` and an optional `email` field -> `{"uid": "..."}`
  (uploads without an email are anonymous; invalid emails get 400)
- `GET /status/<uid>` or `GET /status?email=...&filename=...` (the latest upload with that filename)
  -> `{"uid", "status", "filename", "timestamp", "finish_time", "error", "explanation"}` (404 if not found)
- `GET /history?email=...` -> a list of the user's uploads, newest first

## Python client

```python
from explainer_client import ExplainerClient

client = ExplainerClient()
uid = client.upload("lecture.pptx", email="me@example.com")
status = client.status(uid)                       # or client.status_by_filename("me@example.com", "lecture.pptx")
if status.is_done():
    print(status.explanation)
print(client.history("me@example.com"))
```

## Single-file script

The original script still works on its own:

```bash
python3 explainer/main.py path/to/lecture.pptx --timeout 30 --concurrency 3 --model gemini-3.5-flash-lite
```

## Tests

```bash
pytest
```

`tests/test_system.py` starts the Web API and the Explainer, uploads `tests/demo.pptx` with the client
(anonymously and with emails) and checks statuses, history and cascade deletes.

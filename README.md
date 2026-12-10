# Gemini Explainer

Explains PowerPoint presentations slide by slide using Google's Gemini model.

The system has three separate components:

- **Web API** (`web_api/`) - a Flask server. Users upload presentations and check their status.
- **Explainer** (`explainer/`) - runs forever, finds new uploads, explains them with Gemini
  (all slides concurrently with `asyncio`) and saves the output JSON.
- **Python client** (`client/`) - a small package for talking to the Web API from Python.

The Web API and the Explainer share two folders: `data/uploads` and `data/outputs`.
Uploads are saved as `<timestamp>_<uid>_<original filename>`, outputs as `<uid>.json`.
Logs are written to `logs/web_api/` and `logs/explainer/` (a new file every day, 5 days kept).

## Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
pip install --editable client
export GEMINI_API_KEY="your-api-key"
```

## Running

In two separate terminals:

```bash
python3 web_api/app.py          # Web API on http://127.0.0.1:8000
python3 explainer/service.py    # Explainer, scans every 10 seconds
```

## Web API

- `POST /upload` with a file field named `file` -> `{"uid": "..."}`
- `GET /status/<uid>` -> `{"status": "done" | "pending" | "not found", "filename", "timestamp", "explanation"}`
  (404 if the UID does not exist)

## Python client

```python
from explainer_client import ExplainerClient

client = ExplainerClient()
uid = client.upload("lecture.pptx")
status = client.status(uid)
if status.is_done():
    print(status.explanation)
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
and checks its status until it is done.

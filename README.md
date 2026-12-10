# Gemini Explainer

Explains PowerPoint presentations slide by slide using Google's Gemini model.
Slides are sent to Gemini concurrently with `asyncio`, and the explanations are saved
as a JSON file next to the presentation (`lecture.pptx` -> `lecture.json`).

## Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
export GEMINI_API_KEY="your-api-key"
```

## Usage

```bash
python3 explainer/main.py path/to/lecture.pptx
python3 explainer/main.py lecture.pptx --timeout 30 --concurrency 3 --model gemini-3.5-flash-lite
```

## Tests

```bash
pytest
```

## Project structure

- `explainer/pptx_parser.py` - extracts and cleans the text of each slide, skipping empty slides
- `explainer/gemini_client.py` - builds the prompt and calls Gemini asynchronously (timeout, 429 retries)
- `explainer/main.py` - CLI, concurrent explanation of all slides, saving the JSON output
- `tests/test_system.py` - system test that runs the script on `tests/demo.pptx`

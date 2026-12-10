import asyncio
import logging
import os

from google import genai
from google.genai import errors

DEFAULT_MODEL = "gemini-3.5-flash-lite"
MAX_RETRIES = 3
RETRY_DELAY_SECONDS = 10

logger = logging.getLogger(__name__)


def create_client() -> genai.Client:
    """Create a Gemini client using the GEMINI_API_KEY environment variable."""
    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY environment variable is not set")
    return genai.Client(api_key=api_key)


def build_prompt(slide_text: str) -> str:
    """Build a beginner-friendly explanation prompt for one slide."""
    return (
        "Please explain the following presentation slide as if teaching a beginner software developer. "
        "Be clear and concise, and give a short example if it helps.\n\n"
        f'"""\n{slide_text}\n"""'
    )


async def explain_text(client: genai.Client, text: str, model: str, timeout: float) -> str:
    """Send one slide to Gemini and return the explanation, retrying on rate limits (429)."""
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            response = await asyncio.wait_for(
                client.aio.models.generate_content(model=model, contents=build_prompt(text)),
                timeout=timeout,
            )
            return response.text.strip()
        except errors.APIError as error:
            if error.code not in (429, 503) or attempt == MAX_RETRIES:
                raise
            logger.warning("Rate limited (429), retrying in %s seconds (attempt %s)", RETRY_DELAY_SECONDS, attempt)
            await asyncio.sleep(RETRY_DELAY_SECONDS)

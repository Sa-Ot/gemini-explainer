import argparse
import asyncio
import json
import logging
from pathlib import Path

from gemini_client import DEFAULT_MODEL, create_client, explain_text
from pptx_parser import extract_slides

logger = logging.getLogger(__name__)


async def explain_slide(client, slide: dict, model: str, timeout: float, semaphore: asyncio.Semaphore) -> dict:
    """Explain one slide. On failure, log the error and return it instead of crashing the whole run."""
    async with semaphore:
        try:
            explanation = await explain_text(client, slide["text"], model, timeout)
            logger.info("Slide %s explained", slide["slide"])
            return {"slide": slide["slide"], "explanation": explanation}
        except asyncio.TimeoutError:
            logger.error("Slide %s timed out after %s seconds", slide["slide"], timeout)
            return {"slide": slide["slide"], "error": f"timed out after {timeout} seconds"}
        except Exception as error:
            logger.error("Slide %s failed: %s", slide["slide"], error)
            return {"slide": slide["slide"], "error": str(error)}


async def explain_presentation(path: Path, model: str, timeout: float, concurrency: int) -> list[dict]:
    """Extract the slides of a presentation and explain all of them concurrently."""
    slides = extract_slides(str(path))
    logger.info("Found %s slides with text in %s", len(slides), path.name)
    client = create_client()
    semaphore = asyncio.Semaphore(concurrency)
    tasks = [explain_slide(client, slide, model, timeout, semaphore) for slide in slides]
    return await asyncio.gather(*tasks)


def save_json(explanations: list[dict], pptx_path: Path) -> Path:
    """Save the explanations next to the presentation, with the same name and a .json extension."""
    output_path = pptx_path.with_suffix(".json")
    output_path.write_text(json.dumps(explanations, indent=2, ensure_ascii=False), encoding="utf-8")
    return output_path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Explain a PowerPoint presentation slide by slide using Gemini.")
    parser.add_argument("pptx", type=Path, help="path to the .pptx file")
    parser.add_argument("--model", default=DEFAULT_MODEL, help=f"Gemini model name (default: {DEFAULT_MODEL})")
    parser.add_argument("--timeout", type=float, default=60, help="timeout per request in seconds (default: 60)")
    parser.add_argument("--concurrency", type=int, default=5, help="max requests at the same time (default: 5)")
    return parser.parse_args()


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    args = parse_args()
    explanations = asyncio.run(explain_presentation(args.pptx, args.model, args.timeout, args.concurrency))
    output_path = save_json(explanations, args.pptx)
    logger.info("Saved explanations to %s", output_path)


if __name__ == "__main__":
    main()

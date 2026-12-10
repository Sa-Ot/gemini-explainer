import re

from pptx import Presentation


def clean_text(text: str) -> str:
    """Collapse repeated whitespace and drop empty lines."""
    lines = text.replace("\x0b", "\n").splitlines()
    cleaned = [re.sub(r"\s+", " ", line).strip() for line in lines]
    return "\n".join(line for line in cleaned if line)


def extract_slide_text(slide) -> str:
    """Return all the text from the text boxes of one slide."""
    texts = [shape.text_frame.text for shape in slide.shapes if shape.has_text_frame]
    return clean_text("\n".join(texts))


def extract_slides(path: str) -> list[dict]:
    """Return a list of {"slide": number, "text": text}, skipping slides without text."""
    presentation = Presentation(path)
    slides = []
    for number, slide in enumerate(presentation.slides, start=1):
        text = extract_slide_text(slide)
        if text:
            slides.append({"slide": number, "text": text})
    return slides

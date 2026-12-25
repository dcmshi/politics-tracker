"""Pages without usable text, read from their image. Each page is paid for once, then kept.

Kept in data/ocr/<first two letters>/<sha256>.json, one file per document.
"""

import base64
import json

from analysis import text
from analysis.client import RequestFailed, now
from analysis.settings import HERE, OCR_ENGINE, digest

PROMPT = HERE / "prompts" / "_ocr.md"
ENGINE_ANSWER_TOKENS = 1000  # the engine's text comes beside the answer, which is not used


def key_of(settings, reader=None):
    """Changes when pages should be read again: another method, model or prompt."""
    return f"{reader or settings.ocr_reader}|{digest(PROMPT.read_text(encoding='utf-8'))}"


def data_url(kind, content):
    return f"data:{kind};base64,{base64.b64encode(content).decode()}"


def read_image(client, settings, model, path, number):
    """The Reply of a vision model that was shown one page."""
    image = data_url("image/jpeg", text.page_image(path, number, settings.config["image_max_side"]))
    content = [
        {"type": "text", "text": PROMPT.read_text(encoding="utf-8")},
        {"type": "image_url", "image_url": {"url": image}},
    ]
    return client.ask(
        model,
        [{"role": "user", "content": content}],
        settings.max_tokens("ocr"),
        model.image_tokens + 400,
    )


def read_with_engine(client, settings, model, path, number):
    """The Reply for one page sent through OpenRouter's PDF parser, its text put in place."""
    file = {"filename": "page.pdf", "file_data": data_url("application/pdf", text.page_pdf(path, number))}
    content = [{"type": "text", "text": "Answer only: done"}, {"type": "file", "file": file}]
    fee = settings.config["ocr_engine_page_fee"]
    reply = client.ask(
        model,
        [{"role": "user", "content": content}],
        ENGINE_ANSWER_TOKENS,
        settings.config["estimate"]["ocr_page_tokens"] * 3,
        plugins=[{"id": "file-parser", "pdf": {"engine": OCR_ENGINE}}],
        fee=fee,
    )
    parts = [part for note in reply.annotations for part in (note.get("file") or {}).get("content") or []]
    reply.text = "\n".join(part["text"] for part in parts if part.get("type") == "text")
    if not reply.text:
        raise RequestFailed("the PDF parser returned no text")
    return reply


def clean(answer):
    answer = answer.strip().removeprefix("```markdown").removeprefix("```").removesuffix("```").strip()
    return "" if answer == "[blank]" else text.tidy(answer)


def read_page(client, settings, reader, path, number):
    """One page read by a model, or by the parsing engine under its own name."""
    if reader == OCR_ENGINE:
        return read_with_engine(client, settings, settings.model("ocr"), path, number)
    return read_image(client, settings, settings.named(reader), path, number)


def reading(client, settings, reader, document, number):
    """One page's reading as it is kept, or None if the request failed or was cut off."""
    try:
        reply = read_page(client, settings, reader, document.path, number)
    except RequestFailed:
        return None
    if reply.finish == "length":
        return None
    return {
        "key": key_of(settings, reader),
        "model": reply.model,
        "at": now(),
        "cost": reply.cost,
        "input_tokens": reply.input_tokens,
        "output_tokens": reply.output_tokens,
        "text": clean(reply.text),
    }


def read_pages(client, settings, document, pages):
    """Fill in the pages that need it, in place.

    Returns (pages that still have no text, {page: numbers in doubt}). A number is in doubt if only
    one of two readings has it. Without a client only pages read earlier are filled in.
    """
    wanted = [page for page in pages if page.status in text.NEEDS_OCR]
    if not wanted:
        return [], {}
    path = text.text_path(settings.ocr, document.sha256)
    kept = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    missing, doubts = [], {}

    def get(name, reader, number):
        entry = kept.get(name)
        if not client or (entry and entry["key"] == key_of(settings, reader)):
            return entry
        if new := reading(client, settings, reader, document, number):
            entry = kept[name] = new
            text.write_json(path, kept)  # after every page: it has been paid for
        return entry

    for page in wanted:
        entry = get(str(page.number), settings.ocr_reader, page.number)
        if not entry:
            missing.append(page.number)
            continue
        page.text = entry["text"]
        page.status = text.TEXT if page.text else text.BLANK
        page.tokens = text.estimate_tokens(page.text)
        if settings.ocr_check and (second := get(f"{page.number}-check", settings.ocr_check, page.number)):
            differ = text.numbers_in(entry["text"]) ^ text.numbers_in(second["text"])
            if differ:
                doubts[page.number] = sorted(differ)
    return missing, doubts

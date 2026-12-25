"""The text of every page, read on this machine and kept so that no file is read twice.

PDFs are read with pypdfium2: it has wheels for every Python and system the project runs on, a
permissive licence (BSD/Apache, where PyMuPDF is AGPL), and it can also draw a page as an image,
which reading scanned pages needs. Web pages (.html, .htm) count as documents of one page.

A PDF's own text loses the empty cells of a table, and often gives it column by column. So a page of
figures is put together from the position of every letter, with its columns kept in line.

Kept in data/text/<first two letters>/<sha256>.json, one file per document.
"""

import ctypes
import hashlib
import io
import json
import math
import os
import re
import statistics
import threading
import time
from dataclasses import asdict, dataclass
from pathlib import Path

import pypdfium2
import pypdfium2.raw as pdfium
from parsel import Selector

# Part of every kept file. Raise it when a change here should make every document be read again.
READER = {".pdf": "pdfium-5"}  # by kind of file
WEB_READER = "html-1"

# What a page's own text is worth. Only NEEDS_OCR pages are ever paid for as images.
TEXT, BLANK, NO_TEXT, JUNK, UNREADABLE = "text", "blank", "no_text", "junk", "unreadable"
REPEATED = "repeated"  # given by the inventory: another file has the same page
NEEDS_OCR = (NO_TEXT, JUNK)

TABLE_ROWS = 3  # a page with this many rows of three numbers or more,
PAIR_ROWS = 5  # this many of two or more,
LONE_NUMBERS = 8  # or lines with one number only (a table given column by column), holds a table
MOST_COLUMNS = 240  # letters across a page, when it is put together from their places

FEW_CHARS = 25  # less than this is a page number or a stamp
SCAN_CHARS = 200  # inside a document, a page of image with less text than this is a stamped scan
SCAN_IMAGE_SHARE = 0.6  # share of the page the image covers

LEADERS = re.compile(r"(?:[.·…_]\s?){5,}")
SPACES = re.compile(r"[ \t\u00a0\u2000-\u200b\u202f]+")
BLANK_LINES = re.compile(r"\n{2,}")
WORD = re.compile(r"[A-Za-zÀ-ÿœŒ]+")  # Latin letters: other alphabets are not judged
NUMBER = re.compile(r"\d[\d,]*(?:\.\d+)?")
TOKEN = re.compile(r"[^\W\d_]+|\d+|[^\w\s]|\n| {3,}")
VOWELS = re.compile(r"[aeiouyàâäéèêëîïôöùûüœæ]", re.IGNORECASE)

# Numbers that look like money: with a dollar sign, thousands separators or "million" after them.
# Small numbers in tables are missed, so a count of these is a floor.
AMOUNT = re.compile(
    r"\$\s?(\d[\d,]*(?:\.\d+)?)|(?<![\d,.])(\d{1,3}(?:,\d{3})+(?:\.\d+)?)(?![\d,]*%)"
    r"|(\d+(?:\.\d+)?)(?=\s(?:million|billion|thousand)\b)"
)

CELL = re.compile(r"(?<![\w.,/-])\(?-?\$?(\d[\d,]*(?:\.\d+)?)\)?(?![\w%/]|[.,]\d)")
YEAR = re.compile(r"(?:19|20)\d\d")
# Three or more numbers side by side, as in a row of a table. A dash stands for an empty cell.
PROSE_BESIDE_PROSE = re.compile(r"[a-z,]{2,}(?: [\w,.'’-]+){3} {2,}(?:[\w,.'’-]+ ){3}")
ROW = re.compile(r"(?:(?<!\S)(?:[($-]*\d[\d,.]*[)%]*|[–—-])\s+){2,}[($-]*\d")
PAIR = re.compile(r"(?:(?<!\S)(?:[($-]*\d[\d,.]*[)%]*|[–—-])\s+){1,}[($-]*\d")

# PDFium may only be used by one thread at a time.
pdfium_lock = threading.Lock()


@dataclass
class Page:
    number: int  # counted from 1 in the file, which can differ from the number printed on the page
    text: str
    status: str
    tokens: int


def tidy(text, keep_columns=False):
    """The text with the layout's debris removed: dot leaders, hard spaces, line-end hyphen marks."""
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    # PDFium marks a hyphen that ends a line with U+FFFE or U+0002; the word goes on below.
    text = re.sub("[\ufffe\x02]\\s*\n?", "", text).replace("\u00ad", "").replace("\x00", "")
    text = LEADERS.sub(" ... ", text)
    if keep_columns:
        return BLANK_LINES.sub("\n", "\n".join(line.rstrip() for line in text.split("\n"))).strip("\n")
    text = SPACES.sub(" ", text)
    return BLANK_LINES.sub("\n", "\n".join(line.strip() for line in text.split("\n"))).strip()


def estimate_tokens(text):
    """About how many tokens a model counts. Tokenizers differ by some 20% on the same text."""
    return sum(
        math.ceil(len(part) / 7) if part[0].isalpha() else math.ceil(len(part) / 3)
        for part in TOKEN.findall(text)
    )


def amounts_in(text):
    """The numbers in a text that look like money, each once, as {value: as printed}."""
    found = {}
    for match in AMOUNT.finditer(text):
        printed = next(filter(None, match.groups())).rstrip(",")
        found.setdefault(float(printed.replace(",", "")), printed)
    return found


def numbers_in(text):
    """Every number in a text, as a set of digits without separators."""
    return {number.replace(",", "").rstrip(".") for number in NUMBER.findall(text)}


def count_amounts(text):
    """(numbers a record should hold, lines they are on), about: for the cost estimate only.

    In a sentence those that look like money; in a row of a table all but years and percentages.
    """
    amounts = lines = 0
    for line in text.split("\n"):
        numbers = [number for number in CELL.findall(line) if not YEAR.fullmatch(number)]
        found = len(numbers) if ROW.search(line) else len(AMOUNT.findall(line))
        amounts += found
        lines += found > 0
    return amounts, lines


def is_junk(text):
    """Whether the text layer is there but does not say what the page shows.

    A font without a character map gives private-use characters, or letters shifted along the
    alphabet, which leave most words without a vowel.
    """
    visible = [char for char in text if not char.isspace()]
    odd = sum(1 for char in visible if char == "\ufffd" or "\ue000" <= char <= "\uf8ff" or char < " ")
    if odd > 0.1 * len(visible):
        return True
    words = [word for word in WORD.findall(text) if len(word) >= 4 and not word.isupper()]
    return len(words) >= 20 and sum(1 for word in words if VOWELS.search(word)) < 0.7 * len(words)


def page_status(text, image_share=0.0, has_content=True, is_cover=False):
    if len(text) < FEW_CHARS:
        return NO_TEXT if has_content else BLANK
    # A cover is often a photo with the title on it, and the title is all there is to read.
    if len(text) < SCAN_CHARS and image_share >= SCAN_IMAGE_SHARE and not is_cover:
        return NO_TEXT
    return JUNK if is_junk(text) else TEXT


def _image_share(page):
    """The largest share of the page covered by one image, from 0 to 1."""
    width, height = page.get_size()
    largest = 0.0
    for image in page.get_objects(filter=[pdfium.FPDF_PAGEOBJ_IMAGE]):
        left, bottom, right, top = image.get_bounds()
        across = min(right, width) - max(left, 0)
        up = min(top, height) - max(bottom, 0)
        largest = max(largest, max(across, 0) * max(up, 0) / (width * height or 1))
    return largest


def has_table(text):
    lines = text.split("\n")
    alone = sum(1 for line in lines if CELL.fullmatch(line.strip()))
    rows, pairs = (sum(1 for line in lines if row.search(line)) for row in (ROW, PAIR))
    return alone >= LONE_NUMBERS or rows >= TABLE_ROWS or pairs >= PAIR_ROWS


def has_columns_of_prose(text):
    """Whether lines run across two columns of sentences, which must be read one after the other.

    A page can hold both that and a table; then the more numerous lines decide.
    """
    beside = len(PROSE_BESIDE_PROSE.findall(text))
    rows = sum(1 for line in text.split("\n") if ROW.search(line))
    return beside >= 2 and 4 * beside > rows


def _letters(page, text_page):
    """Every visible letter as (left, right, baseline, size, letter, how it follows), the page upright.

    The last is "" for a letter that directly follows the one before it in the file, " " for one
    after a space, and None for one that is somewhere else.
    """
    width, height = page.get_size()
    turned = page.get_rotation()
    x, y = ctypes.c_double(), ctypes.c_double()
    follows = None
    for index in range(text_page.count_chars()):
        letter = chr(pdfium.FPDFText_GetUnicode(text_page, index))
        if letter.isspace():
            follows = " " if letter == " " or letter == "\u00a0" else None
            continue
        if letter < " " or not pdfium.FPDFText_GetCharOrigin(text_page, index, x, y):
            continue
        left, bottom, right, top = text_page.get_charbox(index)
        across, up = (left, right), (bottom, top)
        line = y.value
        if turned == 90:
            across, up, line = (bottom, top), (left, right), height - x.value
        elif turned == 180:
            across, up, line = (width - right, width - left), up, height - y.value
        elif turned == 270:
            across, up, line = (width - top, width - bottom), (left, right), x.value
        yield across[0], across[1], line, up[1] - up[0], letter, follows
        follows = ""


def table_text(page, text_page):
    """The page's text with each piece at its place across the page, so that columns stay in line."""
    letters = list(_letters(page, text_page))
    if not letters:
        return ""
    size = statistics.median(letter[3] for letter in letters) or 1
    wide = statistics.median(right - left for left, right, *_ in letters) * 1.25
    # Some files give every letter no width at all.
    wide = max(wide, max(page.get_size()) / MOST_COLUMNS)
    lines = []
    for letter in sorted(letters, key=lambda letter: -letter[2]):
        if lines and lines[-1][0][2] - letter[2] < 0.5 * size:
            lines[-1].append(letter)
        else:
            lines.append([letter])
    rows = []
    for line in lines:
        row, end = "", None
        for left, right, _, _, letter, follows in sorted(line, key=lambda letter: letter[:2]):
            if end is None or (follows != "" and left - end > 1.5 * wide):
                row = f"{row}{'  ' if row else ''}".ljust(min(int(left / wide), 2 * MOST_COLUMNS))
            elif follows != "" and (follows or left - end > 0.3 * wide):
                row += " "
            row += letter
            end = right
        rows.append(row)
    margin = min(len(row) - len(row.lstrip()) for row in rows)
    joined = "\n".join(row[margin:] for row in rows)
    # PDFium gives a letter outside the usual range, such as a mathematical one, in two halves.
    return joined.encode("utf-16", "surrogatepass").decode("utf-16", "replace")


def fingerprint(page):
    """The same for two copies of a page; None for a page too short to be told from others."""
    if page.status != TEXT or page.tokens < 150:
        return None
    words = "".join(char for char in page.text.lower() if char.isalnum())
    return hashlib.sha256(words.encode()).hexdigest()[:16]


def _read_pdf_page(document, index):
    try:
        page = document[index]
    except pypdfium2.PdfiumError:
        return Page(index + 1, "", UNREADABLE, 0)
    try:
        text_page = page.get_textpage()
        text = tidy(text_page.get_text_range())
        if has_table(text):
            table = tidy(table_text(page, text_page), keep_columns=True)
            if table and not has_columns_of_prose(table):
                text = table
        text_page.close()
        image_share, has_content = 0.0, True
        if len(text) < SCAN_CHARS:
            image_share = _image_share(page)
            has_content = next(iter(page.get_objects()), None) is not None
        status = page_status(text, image_share, has_content, is_cover=index in (0, len(document) - 1))
        return Page(index + 1, text, status, estimate_tokens(text))
    except pypdfium2.PdfiumError:
        return Page(index + 1, "", NO_TEXT, 0)
    finally:
        page.close()


def read_pdf(path):
    with pdfium_lock:
        document = pypdfium2.PdfDocument(path)
        try:
            return [_read_pdf_page(document, index) for index in range(len(document))]
        finally:
            document.close()


def outline(path, levels):
    """The document's bookmarks as [(title, page)], down to ``levels`` deep. Many PDFs have none."""
    if Path(path).suffix.lower() != ".pdf":
        return []
    found = []
    with pdfium_lock:
        document = pypdfium2.PdfDocument(path)
        try:
            for bookmark in document.get_toc(max_depth=15):
                target = bookmark.get_dest()
                page = target.get_index() if target else None
                title = SPACES.sub(" ", bookmark.get_title() or "").strip()
                if bookmark.level < levels and page is not None and title:
                    found.append((title, page + 1))
        except pypdfium2.PdfiumError:
            return []
        finally:
            document.close()
    return found


def read_web_page(path, content):
    """The words of a web page, from the first element matching the CSS selector ``content``."""
    source = Path(path).read_bytes()
    try:
        selector = Selector(source.decode("utf-8"))
    except UnicodeDecodeError:  # pages from the 1990s
        selector = Selector(source.decode("cp1252", errors="replace"))
    found = selector.css(content) or selector.css("body")
    parts = found[:1].xpath(".//text()[not(ancestor::script) and not(ancestor::style)]").getall()
    text = tidy("\n".join(part.strip() for part in parts))
    return [Page(1, text, TEXT if len(text) >= FEW_CHARS else BLANK, estimate_tokens(text))]


def reader_of(path):
    return READER.get(Path(path).suffix.lower(), WEB_READER)


def text_path(folder, sha256):
    return Path(folder) / sha256[:2] / f"{sha256}.json"


def write_json(path, content, indent=1):
    """Write a file in one step, so that a stopped run leaves no half of one."""
    path.parent.mkdir(parents=True, exist_ok=True)
    partial = path.with_name(f"{path.name}.{os.getpid()}-{threading.get_ident()}.part")
    partial.write_text(json.dumps(content, ensure_ascii=False, indent=indent), encoding="utf-8")
    for wait in (0.1, 0.5, 2, 5):
        try:
            partial.replace(path)
            return
        except PermissionError:  # Windows, while another program has the file open
            time.sleep(wait)
    partial.replace(path)


def pages_of(path, sha256, folder, content="body"):
    """Every page of a document, from the kept text if this version of the file was read before."""
    kept = text_path(folder, sha256)
    if kept.exists():
        record = json.loads(kept.read_text(encoding="utf-8"))
        if record["reader"] == reader_of(path):
            return [Page(**page) for page in record["pages"]]
    error = None
    if Path(path).suffix.lower() == ".pdf":
        try:
            pages = read_pdf(path)
        except pypdfium2.PdfiumError as problem:  # damaged, or locked with a password
            pages, error = [], str(problem)
    else:
        pages = read_web_page(path, content)
    write_json(
        kept,
        {
            "sha256": sha256,
            "reader": reader_of(path),
            "error": error,
            "pages": [asdict(page) for page in pages],
        },
    )
    return pages


def page_image(path, number, max_side):
    """One page drawn as a JPEG, its longer side at most ``max_side`` pixels."""
    with pdfium_lock:
        document = pypdfium2.PdfDocument(path)
        try:
            page = document[number - 1]
            image = page.render(scale=max_side / max(page.get_size())).to_pil().convert("RGB")
        finally:
            document.close()
    buffer = io.BytesIO()
    image.save(buffer, "JPEG", quality=80)
    return buffer.getvalue()


def page_pdf(path, number):
    """One page as a PDF of its own."""
    with pdfium_lock:
        document, single = pypdfium2.PdfDocument(path), pypdfium2.PdfDocument.new()
        try:
            single.import_pages(document, [number - 1])
            buffer = io.BytesIO()
            single.save(buffer)
        finally:
            single.close()
            document.close()
    return buffer.getvalue()

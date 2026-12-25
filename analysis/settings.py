"""config.yaml and documents.yaml, read once and checked."""

import copy
import hashlib
import json
from dataclasses import dataclass, field, replace
from datetime import UTC, date, datetime
from functools import cached_property
from pathlib import Path

import yaml

from ingest.sectors import SECTORS
from tracker_scrapers.held import is_held

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
DATA = ROOT / "data"

# The version of the output formats. The owner confirmed v1 on 2026-12-24; v2 adds fields
# to it (DESIGN.md). A change of the fields makes every document be read, and paid for, again.
FORMAT = "v2"

# OpenRouter's PDF parser for scans. It can stand in for a model as ocr_method, or as a candidate.
OCR_ENGINE = "mistral-ocr"


@dataclass(frozen=True)
class Model:
    """One model with the most we pay for it, in dollars per million tokens."""

    name: str  # as in config.yaml: the id, with @effort if another than its usual one
    id: str
    input: float
    output: float
    context: int
    reasoning: str = "none"
    thinking_tokens: int = 0  # assumed per request, from its effort
    image_tokens: int = 2000
    promotion: dict | None = None  # {"input", "output", "until"}: the price asked until that day

    def cost(self, input_tokens, output_tokens):
        return (input_tokens * self.input + output_tokens * self.output) / 1e6


@dataclass(frozen=True)
class DocumentType:
    """A kind of document: its prompt, output format and assumed length of the answers."""

    name: str
    output_share: float
    folder: Path = HERE

    @cached_property
    def prompt(self):
        rules = (self.folder / "prompts" / "_rules.md").read_text(encoding="utf-8")
        own = (self.folder / "prompts" / f"{self.name}.md").read_text(encoding="utf-8")
        sectors = "\n".join(
            f"- {name}: {meaning.split(' In the by-function data')[0]}" for name, meaning, _ in SECTORS
        )
        return f"{rules}\n{own}".replace("{{sectors}}", sectors)

    @cached_property
    def schema(self):
        """The output format, with the project's own list of sectors where the file says "@sectors"."""
        text = (self.folder / "schemas" / f"{self.name}.json").read_text(encoding="utf-8")
        names = ", ".join(json.dumps(name) for name, *_ in SECTORS)
        return json.loads(text.replace('"@sectors"', names))

    @cached_property
    def version(self):
        """Changes with any edit of the prompt or the output format."""
        combine = (self.folder / "prompts" / "_combine.md").read_text(encoding="utf-8")
        return digest(FORMAT, self.prompt, combine, json.dumps(self.schema, sort_keys=True))


@dataclass(frozen=True)
class Family:
    """Documents of one kind from one publisher, saved in one folder."""

    name: str
    title: str
    publisher: str
    level: str
    type: DocumentType
    folder: str
    files: str = "*.pdf"
    skip: str | None = None
    content: str = "body"
    default: bool = True

    @property
    def held(self):
        """Whether its publisher has yet to agree to any reuse: then nothing of it is sent to a model."""
        return is_held(*self.folder.split("/"))


@dataclass
class Settings:
    config: dict
    families: dict
    data: Path = DATA
    models: dict = field(init=False)

    def __post_init__(self):
        self.models = {name: Model(name, name, **values) for name, values in self.config["models"].items()}
        for name, model in self.models.items():
            self.models[name] = replace(model, thinking_tokens=self.thinking(model.reasoning))
        for job in self.config["jobs"].values():
            self.named(job["model"])
        for name in [name for job in self.config["jobs"] for name in self.config["eval"].get(job, [])]:
            if name != OCR_ENGINE:
                self.named(name)
        if self.ocr_check and maker(self.ocr_check) == maker(self.ocr_reader):
            raise SystemExit("ocr_check must name a model from another maker than the ocr model")

    def at_promotions(self, today=None):
        """These settings at the prices asked today, or None if no promotion is on."""
        today = today or datetime.now(UTC).date()
        now = copy.copy(self)
        now.models = {
            name: replace(model, input=model.promotion["input"], output=model.promotion["output"])
            if model.promotion and today <= model.promotion["until"]
            else model
            for name, model in self.models.items()
        }
        return now if now.models != self.models else None

    def promotion_end(self) -> date | None:
        """The first day that a promotion now counted on ends."""
        return min(
            (model.promotion["until"] for model in self.models.values() if model.promotion), default=None
        )

    @cached_property
    def scans(self):
        """Real scans with their numbers typed in: [{"file", "page", "numbers", ...}]."""
        scans = yaml.safe_load((HERE / "scans.yaml").read_text(encoding="utf-8")) or []
        return [
            {**scan, "numbers": [n for row in (scan.get("rows") or {}).values() for n in str(row).split()]}
            for scan in scans
        ]

    def thinking(self, effort):
        known = self.config["estimate"]["thinking_tokens"]
        if effort not in known:
            raise SystemExit(f"{effort} is not an effort: use one of {', '.join(known)}")
        return known[effort]

    def named(self, name):
        """The model for a name in config.yaml, which can be <id> or <id>@<effort>."""
        base, _, effort = name.partition("@")
        if base not in self.models:
            raise SystemExit(f"{base} has no price: add it to models in analysis/config.yaml")
        if not effort:
            return self.models[base]
        return replace(self.models[base], name=name, reasoning=effort, thinking_tokens=self.thinking(effort))

    def model(self, job):
        return self.named(self.config["jobs"][job]["model"])

    @property
    def ocr_reader(self):
        """What reads scanned pages: a model, or the parsing engine."""
        return OCR_ENGINE if self.config["ocr_method"] == OCR_ENGINE else self.model("ocr").name

    @property
    def ocr_check(self):
        """What reads them a second time, or None."""
        check = self.config["ocr_check"]
        return check["model"] if check["enabled"] else None

    def max_tokens(self, job):
        return self.config["jobs"][job]["max_tokens"]

    @property
    def raw(self):
        return self.data / "raw"

    @property
    def texts(self):
        return self.data / "text"

    @property
    def ocr(self):
        return self.data / "ocr"

    @property
    def extracted(self):
        return self.data / "extracted"


def maker(name):
    return "mistralai" if name == OCR_ENGINE else name.split("/")[0]


def digest(*parts):
    return hashlib.sha256("\x00".join(parts).encode()).hexdigest()[:12]


def load(data=DATA):
    config = yaml.safe_load((HERE / "config.yaml").read_text(encoding="utf-8"))
    documents = yaml.safe_load((HERE / "documents.yaml").read_text(encoding="utf-8"))
    types = {name: DocumentType(name, **values) for name, values in documents["types"].items()}
    families = {
        name: Family(name=name, type=types[values.pop("type")], **values)
        for name, values in documents["families"].items()
    }
    return Settings(config, families, Path(data))

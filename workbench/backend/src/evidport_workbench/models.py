"""HTTP contracts. All offsets count Unicode code points and use half-open intervals."""

from __future__ import annotations

from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

Mode = Literal["human_review", "pure_hazard", "hybrid_hazard_first", "prefer_sentence_positions"]
MODES: tuple[Mode, ...] = (
    "human_review",
    "pure_hazard",
    "hybrid_hazard_first",
    "prefer_sentence_positions",
)
Profile = Literal["literature-claim", "gene-disease-validity", "general"]
Text = Annotated[str, Field(min_length=1, max_length=4000, pattern=r"\S")]
Identifier = Annotated[str, Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9_.:-]{0,79}$")]
BBox = tuple[float, float, float, float]


class Model(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class OCRReading(Model):
    text: Annotated[str, Field(min_length=1, max_length=16000)]
    engine: Text
    engine_version: Text


class Block(Model):
    id: Identifier
    kind: Literal["paragraph", "heading", "table"] = "paragraph"
    label: Text
    text: Annotated[str, Field(min_length=1, max_length=16000, pattern=r"\S")]
    bbox: BBox
    evidence_type: Literal["publication_result", "classification_record", "evidence_assessment"] = (
        "publication_result"
    )
    scope: list[Text] | None = Field(default=None, min_length=1, max_length=12)
    independent_reading: OCRReading | None = None
    start: int | None = Field(default=None, ge=0, description="Page-local offset, derived if omitted")
    # None means typography was not recorded. An empty list means inspected and clear.
    superscripts: list[tuple[int, int]] | None = None
    symbol_font_spans: list[tuple[int, int]] | None = None

    @model_validator(mode="after")
    def check_ranges(self) -> Self:
        for a, b in (self.superscripts or []) + (self.symbol_font_spans or []):
            if not 0 <= a < b <= len(self.text):
                raise ValueError("Typography span outside block")
        return self


class Page(Model):
    number: int = Field(ge=1)
    width: float = Field(default=612.0, gt=0)
    height: float = Field(default=792.0, gt=0)
    blocks: list[Block] = Field(min_length=1, max_length=64)

    @model_validator(mode="after")
    def layout(self) -> Self:
        offset = 0
        for b in self.blocks:
            x0, y0, x1, y1 = b.bbox
            if not (0 <= x0 < x1 <= self.width and 0 <= y0 < y1 <= self.height):
                raise ValueError("Block exceeds page bounds")
            if b.start is not None and b.start != offset:
                raise ValueError("Block offset differs from page text")
            b.start = offset
            offset += len(b.text) + 2
        return self


class Document(Model):
    id: Identifier
    title: Text
    collection: Text
    authors: Text
    edition: Text
    retrieved_at: Annotated[str, Field(pattern=r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$")]
    pages: list[Page] = Field(min_length=1, max_length=32)

    @model_validator(mode="after")
    def check_ids(self) -> Self:
        ids = [b.id for p in self.pages for b in p.blocks]
        numbers = [p.number for p in self.pages]
        if len(ids) != len(set(ids)) or numbers != sorted(set(numbers)):
            raise ValueError("Use unique block IDs and ascending, unique page numbers")
        if sum(len(b.text) for p in self.pages for b in p.blocks) > 180000:
            raise ValueError("Document exceeds 180,000 characters")
        return self


class Claim(Model):
    subject: Text
    predicate: Annotated[str, Field(pattern=r"^[a-z][a-z_]{0,79}$")]
    object: Text
    subject_type: Literal["variant", "gene"] = "variant"
    object_type: Literal["phenotype", "disease"] = "phenotype"
    scope: list[Text] = Field(default_factory=lambda: ["taxon:9606"], min_length=1, max_length=12)

    @property
    def sentence(self) -> str:
        return f"{self.subject} {self.predicate.replace('_', ' ')} {self.object}"


class Selection(Model):
    block_id: Identifier
    claim: Claim
    quote: Text
    first_sentence: int | None = Field(default=None, ge=1)
    last_sentence: int | None = Field(default=None, ge=1)


class AuditRequest(Selection):
    document: Document
    profile: Profile = "literature-claim"
    admission_mode: Mode = "hybrid_hazard_first"
    enable_semantic_support: bool = True

    @model_validator(mode="after")
    def check_selection(self) -> Self:
        if not any(b.id == self.block_id for p in self.document.pages for b in p.blocks):
            raise ValueError("Selected block is absent")
        if self.last_sentence is not None and self.first_sentence is None:
            raise ValueError("Provide first_sentence with last_sentence")
        return self


class Preset(Selection):
    id: Identifier
    label: Text


class CaseInfo(Model):
    id: Identifier
    title: str
    category: str
    accent: Literal["green", "rose", "amber"]


class Case(CaseInfo):
    document: Document
    profile: Profile
    presets: list[Preset]


class Provenance(Model):
    document_id: str
    source_sha256: str
    citation: str
    page: int
    block_id: str
    bbox: BBox
    block_span: tuple[int, int] | None
    page_span: tuple[int, int] | None
    exact: bool


class Admission(Model):
    mode: Mode
    admitted: bool
    route: str | None
    reason: str
    blocking: list[str]
    human_review: str
    ocr_status: str


class Diagnostic(Model):
    rule_id: str
    severity: str
    message: str
    field_path: str
    blocking_uses: list[str]


class Semantic(Model):
    label: str
    reason: str
    explanation: str
    quote_verified: bool


class ChecklistItem(Model):
    label: str
    passed: bool
    detail: str


QueueStatus = Literal["clear", "needs_review", "rejected"]


class AuditCard(Model):
    schema_version: Literal[1] = 1
    audit_id: str
    versions: dict[str, str]
    claim: Claim
    quote: str
    profile: Profile
    profile_sha256: str
    provenance: Provenance
    hazards: list[str]
    hazard_scope: Literal["sentence", "block"]
    admission: Admission
    diagnostics: list[Diagnostic]
    semantic: Semantic
    validator_status: str
    review_queue: QueueStatus
    checklist: list[ChecklistItem]
    markdown: str


class Health(Model):
    status: Literal["ok"] = "ok"
    versions: dict[str, str]
    capabilities: list[str]
    admission_modes: tuple[Mode, ...] = MODES


class MCPConfig(Model):
    claude_desktop: str
    codex_cli: str
    cursor: str

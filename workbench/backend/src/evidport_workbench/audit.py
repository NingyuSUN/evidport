"""Connect a content-addressed source snapshot to a quote-specific BEV grounder."""

from __future__ import annotations

import hashlib
import json
import os
from importlib.metadata import version
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

from bioevidence_validator.draft import build_record
from bioevidence_validator.engine import Finding, validate_record
from bioevidence_validator.grounding import finding
from evidport.quoting import sentence_bounds, sentences
from evidport.store import Store, _match_starts
from evidport.verification import collapsed_positions, compute_quote_hazards

from .models import (
    Admission,
    AuditCard,
    AuditRequest,
    Block,
    ChecklistItem,
    Diagnostic,
    Health,
    Page,
    Provenance,
    QueueStatus,
    Semantic,
)

RESOURCE_DIR = Path(__file__).parent / "resources"


def health() -> Health:
    return Health(
        versions={
            key: version(name)
            for key, name in [
                ("evidport", "evidport"),
                ("bioevidence_validator", "bioai-evidence-validator"),
            ]
        },
        capabilities=[
            "quote_hazards",
            "sentence_positions",
            "BEV027",
            "literature-claim",
            "gene-disease-validity",
            "static_replay",
        ],
    )


def canonical(data: Any) -> bytes:
    return json.dumps(data, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


class QuoteGrounder:
    """Supply BEV with the single evidence item bound to this request's checked citation."""

    name = "workbench_evidport_quote"

    def __init__(self, provenance: Provenance, quote: str, admission: Admission):
        self.provenance = provenance
        self.quote = quote
        self.admission = admission

    def check_with_verified_quotes(self, record: dict[str, Any]) -> tuple[list[Finding], set[str]]:
        (item,) = record["evidence_items"]
        (source,) = record["source_artifacts"]
        path = "$.evidence_items[0]"
        if (
            item["locator"] != self.provenance.citation
            or item["extracted_text"] != self.quote
            or source["sha256"] != self.provenance.source_sha256
            or not self.provenance.exact
        ):
            return [
                finding(record, "BEV017", "A unique verbatim quote at this locator is required.", path)
            ], set()
        if not self.admission.admitted:
            reasons = ", ".join(self.admission.blocking) or self.admission.reason
            return [
                finding(record, "BEV015", f"Quote admission requires review ({reasons}).", path)
            ], set()
        return [], {item["id"]}

    def check(self, record: dict[str, Any]) -> list[Finding]:
        return self.check_with_verified_quotes(record)[0]


def _raw_span(text: str, lo: int, hi: int) -> tuple[int, int]:
    positions: list[int] = collapsed_positions(text)
    start = next(i for i, ch in enumerate(text) if not ch.isspace() and positions[i] == lo)
    end = next(i for i, ch in enumerate(text) if not ch.isspace() and positions[i] == hi - 1) + 1
    return start, end


def locate(req: AuditRequest, block: Block) -> tuple[int, int] | None:
    text, quote = block.text, req.quote
    if req.first_sentence is not None:
        lo, hi = sentence_bounds(text, req.first_sentence, req.last_sentence)
        # Map collapsed sentence coordinates back to the unmodified source, including line breaks.
        start, end = _raw_span(text, lo, hi)
        if " ".join(text[start:end].split()) != " ".join(quote.split()):
            raise ValueError("Quote differs from the selected source sentence range")
        return start, end
    # Store.check matches boundary-valid collapsed whitespace. Derive the raw span from the same occurrence.
    starts: list[int] = list(_match_starts(text, quote))
    if len(starts) != 1:
        return None
    lo = starts[0]
    hi = lo + len(" ".join(quote.split()))
    return _raw_span(text, lo, hi)


def check_source(
    req: AuditRequest, page: Page, block: Block, root: Path
) -> tuple[Provenance, Admission, list[str]]:
    doc = req.document
    span = locate(req, block)
    snapshot = root / "source.json"
    snapshot.write_bytes(canonical(doc.model_dump()))
    store = Store(root / "store")
    source = store.ingest(snapshot, doc.id)
    blocks = [
        {
            "id": b.id,
            "kind": b.kind,
            "text": b.text,
            "locator": {"page": p.number, "bbox": b.bbox},
            **b.model_dump(
                include={"superscripts", "symbol_font_spans", "independent_reading"}, exclude_none=True
            ),
        }
        for p in doc.pages
        for b in p.blocks
    ]
    conversion = store.add_conversion(
        source["source_id"], parser="workbench-page-blocks", parser_version="1", blocks=blocks
    )
    citation = f"evidence:{conversion['conversion_id']}#{block.id}"
    if req.first_sentence is None:
        checked = store.check(citation, req.quote, admission=req.admission_mode)
    else:
        checked = store.check(
            citation,
            first_sentence=req.first_sentence,
            last_sentence=req.last_sentence,
            admission=req.admission_mode,
        )
    exact = span is not None and checked["quote_matches"]
    if not exact:
        span = None
    gate = checked.get("hazard_gate", {})
    scoped = None
    if span:
        positions = collapsed_positions(block.text)
        start = positions[span[0]]
        end = positions[span[1] - 1] + 1
        touched = [(a, b) for a, b in sentences(block.text) if a < end and b > start]
        if touched:
            scoped = (touched[0][0], touched[-1][1])
    flags = compute_quote_hazards(store.get(citation)["block"], span=scoped)["codes"]
    blocking = gate.get("blocking", [])
    if not exact:
        blocking = ["verbatim_location_required"]
    admitted = bool(exact and checked["admitted"])
    offset = block.start or 0
    provenance = Provenance(
        document_id=doc.id,
        source_sha256=source["sha256"],
        citation=citation,
        page=page.number,
        block_id=block.id,
        bbox=block.bbox,
        block_span=span,
        page_span=(offset + span[0], offset + span[1]) if span else None,
        exact=exact,
    )
    admission = Admission(
        mode=req.admission_mode,
        admitted=admitted,
        route=checked["admission_route"] if admitted else None,
        reason=checked["reason"] if exact else blocking[0],
        blocking=blocking,
        human_review=checked["review_status"],
        ocr_status=checked["machine_verification"]["status"],
    )
    return provenance, admission, list(gate.get("codes", flags)) if exact else list(flags)


EXPLANATIONS = {
    "aligned_assertion": "The claim and its source quote agree on the assertion and stated scope.",
    "ratio_direction": "The reported and claimed ratios fall on opposite sides of 1.",
    "numeric_mismatch": "The value in the claim falls outside the range supported by the quote.",
    "opposite_direction": "The claim reverses the direction reported in the source.",
    "quote_not_verified": "The quote needs source admission before semantic support can be assessed.",
    "ambiguous_assertion": "The deterministic checker could not resolve this wording.",
    "scope_not_stated": "The claim and its quotation specify different levels of scope.",
}


def evaluate(req: AuditRequest) -> AuditCard:
    scratch = Path(os.getenv("EVIDPORT_WORK_DIR", ".workbench/tmp"))
    scratch.mkdir(parents=True, exist_ok=True)
    page, block = next((p, b) for p in req.document.pages for b in p.blocks if b.id == req.block_id)
    with TemporaryDirectory(dir=scratch) as directory:
        prov, admission, flags = check_source(req, page, block, Path(directory))
    clingen = req.profile == "gene-disease-validity"
    evidence_type = block.evidence_type
    claim, doc = req.claim, req.document
    record = build_record(
        {
            "id": f"workbench:{doc.id}",
            "profile": req.profile,
            "uses": ["research_summary"],
            "statement": {
                "subject": {"id": "local:subject", "label": claim.subject, "type": claim.subject_type},
                "predicate": claim.predicate,
                "object": {"id": "local:object", "label": claim.object, "type": claim.object_type},
                "scope": claim.scope,
            },
            "sources": [
                {
                    "id": "source",
                    "uri": f"urn:workbench:{doc.id}",
                    "title": doc.title,
                    "type": "registry_snapshot" if clingen else "local_file",
                    "version": doc.edition,
                    "retrieved_at": doc.retrieved_at,
                    "sha256": prov.source_sha256,
                }
            ],
            "evidence": [
                {
                    "source": "source",
                    "locator": prov.citation,
                    "text": req.quote,
                    "type": evidence_type,
                    "method": "deterministic_parser",
                    "scope": block.scope or ["scope:unspecified"],
                }
            ],
        }
    )
    profile = RESOURCE_DIR / "gene-disease-validity.yaml" if clingen else req.profile
    report = validate_record(
        record,
        profile=profile,
        grounders=[QuoteGrounder(prov, req.quote, admission)],
        semantic_support=req.enable_semantic_support,
    )
    checks = report.get("semantic_support", {}).get("checks", [])
    if checks:
        result = checks[0]
        reason = result["reason"]
        semantic = Semantic(
            label=result["label"],
            reason=reason,
            quote_verified=result["quote_verified"],
            explanation=EXPLANATIONS.get(reason, f"Validator finding: {reason.replace('_', ' ')}."),
        )
    elif req.enable_semantic_support:
        semantic = Semantic(
            label="unassessable",
            reason="invalid_record",
            quote_verified=False,
            explanation="Record validation must complete before semantic comparison.",
        )
    else:
        semantic = Semantic(
            label="disabled",
            reason="disabled",
            quote_verified=False,
            explanation="Semantic support is switched off for this audit.",
        )
    findings = [Diagnostic.model_validate(row) for row in report["findings"]]
    status = report["overall_status"]
    queue: QueueStatus = (
        "rejected"
        if status == "rejected"
        else "clear"
        if admission.admitted and status == "admitted"
        else "needs_review"
    )
    codes = {f.rule_id for f in findings}
    checklist = [
        ChecklistItem(
            label="Source snapshot", passed=True, detail=f"SHA-256 · {prov.source_sha256[:12]}"
        ),
        ChecklistItem(
            label="Verbatim location", passed=prov.exact, detail=f"Page {prov.page} · {prov.block_id}"
        ),
        ChecklistItem(
            label="Quote admission",
            passed=admission.admitted,
            detail=", ".join(admission.blocking) or admission.reason,
        ),
        ChecklistItem(
            label="Research summary", passed=status == "admitted", detail=f"{req.profile} · {status}"
        ),
        ChecklistItem(
            label="Evidence contract",
            passed=report["schema_valid"]
            and not codes.intersection({"BEV003", "BEV005", "BEV006", "BEV007"}),
            detail=f"{evidence_type} · {', '.join(claim.scope)}",
        ),
    ]
    audit_id = hashlib.sha256(
        canonical(
            [
                report["input_sha256"],
                report["profile_sha256"],
                report["schema_sha256"],
                req.model_dump(exclude={"document", "claim"}),
                health().versions,
            ]
        )
    ).hexdigest()[:16]
    card = AuditCard(
        audit_id=audit_id,
        versions=health().versions,
        hazard_scope="sentence" if prov.exact else "block",
        claim=claim,
        quote=req.quote,
        profile=req.profile,
        profile_sha256=report["profile_sha256"],
        provenance=prov,
        hazards=flags,
        admission=admission,
        diagnostics=findings,
        semantic=semantic,
        validator_status=status,
        review_queue=queue,
        checklist=checklist,
        markdown="",
    )
    card.markdown = render_markdown(card)
    return card


def render_markdown(card: AuditCard) -> str:
    p = card.provenance
    lines = [
        "# Evidence audit card",
        "",
        f"Audit `{card.audit_id}` · {card.review_queue}",
        "",
        "## Claim",
        "",
        "    " + card.claim.sentence.replace("\n", "\n    "),
        "",
        "## Verbatim quotation",
        "",
        "    " + card.quote.replace("\n", "\n    "),
        "",
        "## Provenance",
        "",
        f"- Source: `{p.document_id}` · SHA-256 `{p.source_sha256}`",
        f"- Locator: `{p.citation}` · page {p.page} · bbox {list(p.bbox)}",
        f"- Raw Unicode offsets [start, end): block {p.block_span}, page {p.page_span}",
        "",
        "## Audit",
        "",
        f"- Profile: {card.profile} · research_summary",
        f"- Admission: {card.admission.mode} · {card.admission.reason}",
        f"- Blocking: {', '.join(card.admission.blocking) or 'none'}",
        f"- OCR hazards: {', '.join(card.hazards) or 'none'}",
        f"- Semantic support: {card.semantic.label} · {card.semantic.explanation}",
        f"- Validator: {card.validator_status}",
        "",
        "## Diagnostics",
        "",
    ]
    return (
        "\n".join(
            lines
            + (
                [f"- {f.rule_id} ({f.severity}): {f.message}" for f in card.diagnostics]
                or ["No findings."]
            )
        )
        + "\n"
    )

"""Offline hazard-gate checks with synthetic text, PDFs, and OCR readings."""

import asyncio
import json

import pymupdf
import pytest

from evidport.adapters import run_baseline
from evidport.cli import main
from evidport.memory import compute_quote_hazards
from evidport.packets import create_packet
from evidport.quoting import sentences
from evidport.store import EvidenceError, Store
from evidport.verification import RegionReader
from evidport.workflow import sync_project

CLEAN = "The sensor recorded 17.25 mL after the second reading."
WRAPPED = "The instru-\nment did not record a second peak at 3.25 mL."
STORED = " ".join(WRAPPED.split())
RENDERED = WRAPPED.replace("-\n", "")
HAZARD_MODES = ("pure_hazard", "hybrid_hazard_first", "prefer_sentence_positions")
MACHINE_MODES = ("independent_reading", *HAZARD_MODES)


def block(text, **fields):
    return {"id": "b1", "kind": "paragraph", "text": text, "superscripts": [], "symbol_font_spans": [],
            "locator": {"page": 1, "bbox": [20, 20, 350, 100]}, **fields}


def stored(tmp_path, text, reading=None, **fields):
    path = tmp_path / "original.pdf"
    with pymupdf.open() as pdf:
        pdf.new_page().insert_text((20, 30), "Synthetic original page.")
        pdf.save(path)
    store = Store(tmp_path / "store")
    source = store.ingest(path, "synthetic-hazard-fixture")
    extra = {"independent_reading": {"text": reading, "engine": "fake", "engine_version": "1"}} if reading else {}
    conversion = store.add_conversion(source["source_id"], parser="fixture", parser_version="1",
                                      blocks=[block(text, **extra, **fields)])
    return store, conversion["citations"][0]


def test_scoped_hazards_follow_collapsed_offsets_and_preserve_advisory_contract():
    text = f" \t{CLEAN}\n\n  {WRAPPED}\n The test used 500 ml at a threshold of 10-8. "
    unit = text.index("ml at")
    exponent = text.index("-8")
    row = block(text, superscripts=[[exponent, exponent + 2]], symbol_font_spans=[[unit, unit + 1]])
    first, second, third = sentences(text)
    assert compute_quote_hazards(row, span=first) == {"codes": [], "prefer_sentence_positions": True}
    assert compute_quote_hazards(row, span=second)["codes"] == ["line_end_hyphenation"]
    assert compute_quote_hazards(row, span=third)["codes"] == ["superscript_position_lost", "symbol_font_letter"]
    assert compute_quote_hazards(row, text_truncated=True) == {
        "codes": ["line_end_hyphenation", "superscript_position_lost", "symbol_font_letter"],
        "prefer_sentence_positions": False,
    }
    assert not compute_quote_hazards(row, span=second, text_truncated=True)["prefer_sentence_positions"]
    for invalid in ((0, 0), (-1, 1), (True, 2), (0, len(text) + 1)):
        with pytest.raises(ValueError, match="collapsed block text"):
            compute_quote_hazards(row, span=invalid)


@pytest.mark.parametrize(("text", "code"), [
    ("The ﬁlm was intact and weighed 2.5 mg.", None),
    ("The result was −2.5 µg and p < 0.05.", None),
    ("The pre-test reading used a smooth baseline.", None),
    ("The soft hy\u00adphen stayed in the stored text.", "line_end_hyphenation"),
    ("The signed result was \x052.5 mg.", "control_character"),
    ("The signed result was \x0c2.5 mg.", "control_character"),
    ("The value contains an invisible 3\u200b2 digit.", "invisible_character"),
    ("The informaƟon came from a detached page.", "unmapped_glyph"),
    ("The replace�ent came from a detached page.", "unmapped_glyph"),
    ("The threshold was p \ue001 0.05.", "unmapped_glyph"),
    ("The printed name was R ¨odel.", "detached_diacritic"),
    ("The sample,which came from the control test, was dry.", "missing_word_space"),
])
def test_scoped_numeric_and_glyph_hazards(text, code):
    assert compute_quote_hazards(block(text), span=sentences(text)[0])["codes"] == ([code] if code else [])


@pytest.mark.parametrize("spans", [None, "", {}, [[0, 999]], [[True, 2]], [[2, 1]]])
def test_scoped_missing_or_malformed_typography_holds(spans):
    row = block(CLEAN, superscripts=spans)
    assert "typography_not_recorded" in compute_quote_hazards(row, span=sentences(CLEAN)[0])["codes"]


def test_four_policies_with_ocr_noise_line_wrap_and_hard_defects(tmp_path):
    hard = "The fold change was \x052.75 after correction."
    store, citation = stored(tmp_path, f"{CLEAN} {WRAPPED} {hard}",
                             f"{CLEAN.replace('17.25', '17.26')} {RENDERED} {hard}")
    expected = {
        "independent_reading": (None, "independent_reading", None),
        "pure_hazard": ("clean_text_layer", None, None),
        "hybrid_hazard_first": ("clean_text_layer", "ocr_tiebreaker", None),
        "prefer_sentence_positions": ("clean_text_layer", "sentence_position", None),
    }
    for mode, routes in expected.items():
        for position, route in enumerate(routes, 1):
            result = store.check(citation, first_sentence=position, admission=mode)
            assert result["admission_route"] == route
            assert result["admitted"] == (route is not None)
            assert result["review_id"] is None and result["scientifically_verified"] is False
            if position == 1 and mode in HAZARD_MODES:
                assert result["machine_verification"] == {"status": "not_run", "blocking": []}
    assert not store.check(citation, STORED)["admitted"]
    assert store.check(citation, STORED, accept_independent_reading=True) == store.check(
        citation, STORED, admission="independent_reading")
    assert "hazard_gate" not in store.check(citation, STORED)
    assert store.reviews(citation) == []


def test_typed_layout_recovery_requires_explicit_position(tmp_path):
    store, citation = stored(tmp_path, f"{CLEAN} {WRAPPED}")
    mode = "prefer_sentence_positions"
    retyped = store.check(citation, RENDERED, admission=mode)
    assert retyped["reason"] == "quote_not_found"
    assert retyped["suggested_quotes"] == [{"quote": STORED, "differences": ["line_end_hyphenation"]}]
    typed = store.check(citation, STORED, admission=mode)
    assert not typed["admitted"] and typed["hazard_gate"]["prefer_sentence_positions"]
    assert typed["hazard_gate"]["blocking"] == ["sentence_position_required"]
    selected = store.check(citation, first_sentence=1, last_sentence=2, admission=mode)
    assert selected["admitted"] and selected["quote"] == f"{CLEAN} {STORED}"
    with pytest.raises(EvidenceError, match="either a quote or sentence positions"):
        store.check(citation, STORED, first_sentence=2, admission=mode)
    with pytest.raises(EvidenceError, match="conflicts"):
        store.check(citation, STORED, accept_independent_reading=True, admission=mode)


@pytest.mark.parametrize("mutation", [
    lambda text: text.replace("3.25", "8.25"),
    lambda text: text.replace("did not", "did"),
    lambda text: text.replace("second peak", "scejnd pxeak"),
])
def test_corrupted_typed_quotation_is_rejected_by_every_mode(tmp_path, mutation):
    store, citation = stored(tmp_path, WRAPPED, RENDERED)
    for mode in ("human_review", *MACHINE_MODES):
        result = store.check(citation, mutation(STORED), admission=mode)
        assert not result["admitted"] and result["reason"] == "quote_not_found"
        assert result["suggested_quotes"] == []


@pytest.mark.parametrize("corrupted", [
    WRAPPED.replace("3.25", "8.25"),
    WRAPPED.replace("3.25", "３.25"),
    WRAPPED.replace("did not", "did"),
    WRAPPED.replace("second peak", "scejnd pxeak"),
])
def test_hybrid_ocr_tiebreaker_holds_altered_digits_negation_and_garbled_text(tmp_path, corrupted):
    store, citation = stored(tmp_path, corrupted, RENDERED)
    result = store.check(citation, first_sentence=1, admission="hybrid_hazard_first")
    assert result["quote_matches"] and not result["admitted"]
    assert result["hazard_gate"]["blocking"] == ["independent_reading_differs"]


@pytest.mark.parametrize(("text", "mark", "code"), [
    ("The signed concentration was \x053.25 mg.", None, "control_character"),
    ("The signal was n\u200bot present.", None, "invisible_character"),
    ("The sample yielded garbled �easurements.", None, "unmapped_glyph"),
    ("The detection threshold was 10-8.", ("superscripts", "-8"), "superscript_position_lost"),
    ("The tube held 500 ml of the example liquid.", ("symbol_font_spans", "ml"), "symbol_font_letter"),
])
def test_flagged_stored_defects_are_held_even_with_shared_ocr_error(tmp_path, text, mark, code):
    fields = {}
    if mark:
        field, token = mark
        start = text.index(token)
        fields[field] = [[start, start + len(token)]]
    store, citation = stored(tmp_path, text, text, **fields)
    for mode in MACHINE_MODES:
        result = store.check(citation, first_sentence=1, admission=mode)
        assert result["quote_matches"] and not result["admitted"]
        diagnostics = result["machine_verification"] if mode == "independent_reading" else result["hazard_gate"]
        assert code in diagnostics["blocking"]


def test_hybrid_missing_ocr_and_hard_hazards_never_fall_back_to_admission(tmp_path):
    text = f"{WRAPPED} The infor-\nmation was garbled by � characters."
    store, citation = stored(tmp_path, text)
    unrecorded = store.check(citation, first_sentence=1, admission="hybrid_hazard_first")
    assert not unrecorded["admitted"] and unrecorded["hazard_gate"]["blocking"] == ["independent_reading_not_recorded"]
    for mode in HAZARD_MODES:
        hard = store.check(citation, first_sentence=2, admission=mode)
        assert not hard["admitted"] and "unmapped_glyph" in hard["hazard_gate"]["blocking"]
        assert hard["machine_verification"]["status"] == "not_run"


@pytest.mark.parametrize(("fields", "code"), [
    ({"kind": "table"}, "not_a_text_paragraph"),
    ({"locator": {"page": 1}}, "no_exact_page_region"),
    ({"issues": ["partial_text"]}, "block_has_extraction_issues"),
    ({"superscripts": None}, "typography_not_recorded"),
])
def test_ineligible_quote_stays_pending_in_every_hazard_mode(tmp_path, fields, code):
    store, citation = stored(tmp_path, CLEAN, CLEAN, **fields)
    for mode in HAZARD_MODES:
        result = store.check(citation, first_sentence=1, admission=mode)
        assert not result["admitted"] and code in result["hazard_gate"]["blocking"]


def test_position_distinguishes_duplicate_text_with_different_typography(tmp_path):
    text = f"{CLEAN} {CLEAN}"
    unit = text.rindex("mL")
    store, citation = stored(tmp_path, text, text, symbol_font_spans=[[unit, unit + 1]])
    for mode in HAZARD_MODES:
        ambiguous = store.check(citation, CLEAN, admission=mode)
        assert not ambiguous["admitted"] and ambiguous["hazard_gate"]["blocking"] == ["ambiguous_quote_position"]
        assert store.check(citation, first_sentence=1, admission=mode)["admitted"]
        assert not store.check(citation, first_sentence=2, admission=mode)["admitted"]
    partial = store.check(citation, "after the second reading", admission="hybrid_hazard_first")
    assert not partial["admitted"]


def test_reviews_and_inspection_take_precedence_over_hazard_gate(tmp_path):
    store, citation = stored(tmp_path, WRAPPED, RENDERED)
    mode = "prefer_sentence_positions"
    packet = create_packet(store, citation, tmp_path / "packets")
    reviewer = {"reviewer": "synthetic reviewer", "reviewer_kind": "human", "note": "offline fixture"}
    assert store.check(citation, admission=mode, first_sentence=1)["admitted"]
    result = store.check(citation, admission=mode, first_sentence=1, require_review=False)
    assert not result["admitted"] and result["reason"] == "inspection_only"
    store.review(citation, STORED, decision="reject", **reviewer)
    assert store.check(citation, admission=mode, first_sentence=1)["reason"] == "reject"
    store.review(citation, STORED, decision="approve", viewed_original=True, packet_id=packet["packet_id"], **reviewer)
    assert store.check(citation, STORED, admission=mode)["admission_route"] == "human_review"
    store.review(citation, STORED, decision="revoke", **reviewer)
    assert store.check(citation, admission=mode, first_sentence=1)["reason"] == "revoke"


def test_baseline_hybrid_scope_runs_existing_ocr_hook_only_for_candidate_regions(tmp_path, monkeypatch):
    path = tmp_path / "paper.pdf"
    with pymupdf.open() as pdf:
        pdf.new_page().insert_text((30, 40), CLEAN)
        pdf.new_page().insert_text((30, 40), WRAPPED)
        pdf.save(path)
    store = Store(tmp_path / "store")
    source = store.ingest(path, "synthetic-regions")
    image_counts = []

    def fake_read_all(self, images):
        assert all(image.startswith(b"\x89PNG\r\n\x1a\n") for image in images)
        image_counts.append(len(images))
        return [RENDERED] * len(images)

    monkeypatch.setattr(RegionReader, "describe", lambda self: {"engine": "fake", "engine_version": "1"})
    monkeypatch.setattr(RegionReader, "read_all", fake_read_all)
    selective = run_baseline(store, source["source_id"], ocr_command=["unused"], ocr_scope="hazard_tiebreaker")
    assert image_counts == [1]
    assert selective["settings"]["independent_reading"]["scope"] == "hazard_tiebreaker"
    assert selective["settings"]["independent_reading"]["blocks_read"] == 1
    assert "independent_reading" not in selective["blocks"][0]
    result = store.check(selective["citations"][1], first_sentence=1, admission="hybrid_hazard_first")
    assert result["admission_route"] == "ocr_tiebreaker"
    image_counts.clear()
    blanket = run_baseline(store, source["source_id"], ocr_command=["unused"])
    assert image_counts == [1, 1]
    assert blanket["settings"]["independent_reading"]["blocks_read"] == 2


def test_cli_opt_in_routes_and_exit_codes(tmp_path, capsys):
    store, citation = stored(tmp_path, WRAPPED, RENDERED)
    command = ["--db", str(store.root), "check", "--citation", citation, "--sentences", "1"]
    for mode, code in (("pure_hazard", 2), ("hybrid_hazard_first", 0), ("prefer_sentence_positions", 0)):
        assert main([*command, "--admission", mode]) == code
        assert json.loads(capsys.readouterr().out)["admitted"] == (code == 0)
    assert main(command) == 2


def test_project_conversion_and_mcp_wire_use_configured_policy(tmp_path, monkeypatch):
    mcp = pytest.importorskip("mcp")
    from evidport.mcp_server import create_server

    title = "Synthetic local quote gate checks independent region selection"
    path = tmp_path / "paper.pdf"
    with pymupdf.open() as pdf:
        page = pdf.new_page()
        page.insert_text((30, 40), title + "\nDOI: 10.5555/hazard-test\n" + CLEAN)
        page.insert_text((30, 120), WRAPPED)
        pdf.save(path)
    config_path = tmp_path / "project.json"
    config = {"schema": 1, "project_id": "synthetic-ocr-gate", "store": "store", "queue": "queue",
              "inbox": "inbox", "runs": "runs", "papers": [{"file": "paper.pdf", "metadata": {
                  "doi": "10.5555/hazard-test", "title": title, "document_id": "synthetic-paper"}}]}
    monkeypatch.setattr(RegionReader, "describe", lambda self: {"engine": "fake", "engine_version": "1"})
    monkeypatch.setattr(RegionReader, "read_all", lambda self, images: [RENDERED] * len(images))

    def sync(mode):
        config["verification"] = {"admission": mode, "ocr_command": ["unused"]}
        config_path.write_text(json.dumps(config), encoding="utf-8")
        result = sync_project(config_path)
        assert not result["errors"]
        return result["papers"][0]["conversion_id"]

    hybrid = sync("hybrid_hazard_first")
    assert sync("hybrid_hazard_first") == hybrid
    store = Store(tmp_path / "store")
    reading = store.conversion(hybrid)["settings"]["independent_reading"]
    assert reading["scope"] == "hazard_tiebreaker" and reading["blocks_read"] == 1
    citation = store.conversion(hybrid)["citations"][1]

    async def check_position(expected_route):
        async with mcp.Client(create_server(config_path)) as client:
            result = await client.call_tool("evidport_evidence_check_quote", {"citation": citation, "first_sentence": 1})
            assert not result.is_error, result.content
            assert result.structured_content["admission_route"] == expected_route

    asyncio.run(check_position("ocr_tiebreaker"))
    config["verification"] = {"admission": "prefer_sentence_positions"}
    config_path.write_text(json.dumps(config), encoding="utf-8")
    asyncio.run(check_position("sentence_position"))
    assert sync("independent_reading") != hybrid


@pytest.mark.parametrize("ctrl", ["\x0b", "\x0c", "\x1c", "\x1d", "\x1e", "\x1f", "\x85"])
def test_whitespace_collapsed_controls_and_inline_soft_hyphens_hold_across_all_paths(tmp_path, ctrl):
    text = f"The mean change was {ctrl}33.33% in treated patients."
    clean_reading = "The mean change was 33.33% in treated patients."
    store, citation = stored(tmp_path, text, clean_reading)
    blk = store.get(citation)["block"]

    # Advisory block-wide compute_quote_hazards (span=None) must match scoped hazards
    advisory = compute_quote_hazards(blk)
    assert advisory == {"codes": ["control_character"], "prefer_sentence_positions": True}

    # Inline soft hyphen without trailing space must also surface in advisory span=None mode
    soft_blk = block("The study observed co\u00adoperation between sub-units.")
    assert compute_quote_hazards(soft_blk) == {
        "codes": ["line_end_hyphenation"],
        "prefer_sentence_positions": True,
    }

    # Both independent_reading and hazard modes must block the quote containing the collapsed control
    for mode in MACHINE_MODES:
        checked = store.check(citation, clean_reading, admission=mode)
        assert checked["quote_matches"] is True
        assert checked["admitted"] is False
        diag = checked["machine_verification"] if mode == "independent_reading" else checked["hazard_gate"]
        assert "control_character" in diag["blocking"]

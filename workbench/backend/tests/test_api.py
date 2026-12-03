import json
import tomllib
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from importlib.metadata import version

import pytest
from evidport.mcp_server import load_project
from evidport_workbench.app import create_app
from evidport_workbench.audit import RESOURCE_DIR
from evidport_workbench.mcp_adapter import audit_evidence
from evidport_workbench.models import AuditRequest
from fastapi.testclient import TestClient


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("EVIDPORT_WORK_DIR", str(tmp_path / "sessions"))
    return TestClient(create_app(tmp_path / "absent"))


def payload(client, case="germline-variant", index=0, **options):
    case = client.get("/api/cases/" + case).json()
    selection = case["presets"][index]
    return {
        "document": case["document"],
        "profile": case["profile"],
        **{k: v for k, v in selection.items() if k not in {"id", "label"}},
        **options,
    }


def evaluated(client, data):
    response = client.post("/api/audit/evaluate", json=data)
    assert response.status_code == 200, response.text
    return response.json()


def test_health_and_case_discovery(client):
    health = client.get("/api/health").json()
    assert health["versions"] == {
        "evidport": version("evidport"),
        "bioevidence_validator": version("bioai-evidence-validator"),
    }
    assert {"BEV027", "quote_hazards", "gene-disease-validity"} <= set(health["capabilities"])
    assert len(health["admission_modes"]) == 4
    cases = client.get("/api/cases").json()
    assert len(cases) == 3
    assert "document" not in cases[0]
    for case in cases:
        doc = client.get("/api/cases/" + case["id"]).json()
        assert len(doc["presets"]) == 2
        for page in doc["document"]["pages"]:
            text = "\n\n".join(b["text"] for b in page["blocks"])
            for b in page["blocks"]:
                assert text[b["start"] : b["start"] + len(b["text"])] == b["text"]
    assert client.get("/api/cases/missing").status_code == 404


def test_real_admission_and_semantic_grounding(client):
    data = payload(client)
    card = evaluated(client, data)
    assert card["admission"]["route"] == "clean_text_layer"
    assert card["admission"]["human_review"] == "pending"
    assert card["semantic"]["label"] == "supported"
    assert card["semantic"]["quote_verified"] is True
    assert card["diagnostics"] == [] and card["review_queue"] == "clear"
    p = card["provenance"]
    assert p["citation"].startswith("evidence:cv_") and p["citation"].endswith("#findings")
    page = data["document"]["pages"][0]
    assert "\n\n".join(b["text"] for b in page["blocks"])[slice(*p["page_span"])] == data["quote"]
    assert page["blocks"][1]["text"][slice(*p["block_span"])] == data["quote"]
    assert data["quote"] in card["markdown"] and p["source_sha256"] in card["markdown"]


def test_numeric_contradiction_disable_and_correct(client):
    data = payload(client, "effect-estimate")
    card = evaluated(client, data)
    assert card["admission"]["admitted"] and card["semantic"]["reason"] == "ratio_direction"
    assert card["semantic"]["label"] == "contradicted"
    assert [f["rule_id"] for f in card["diagnostics"]] == ["BEV027"]
    assert card["review_queue"] == "needs_review"
    off = evaluated(client, {**data, "enable_semantic_support": False})
    assert off["semantic"]["label"] == "disabled" and off["diagnostics"] == []
    assert off["audit_id"] != card["audit_id"]
    assert evaluated(client, payload(client, "effect-estimate", 1))["semantic"]["label"] == "supported"


@pytest.mark.parametrize(
    "mode", ["human_review", "pure_hazard", "hybrid_hazard_first", "prefer_sentence_positions"]
)
def test_numeric_layout_hazard_never_auto_admitted(client, mode):
    data = payload(client, "registry-scan", admission_mode=mode)
    card = evaluated(client, data)
    assert set(card["hazards"]) == {"superscript_position_lost", "line_end_hyphenation"}
    assert (
        card["profile_sha256"]
        == sha256((RESOURCE_DIR / "gene-disease-validity.yaml").read_bytes()).hexdigest()
    )
    assert card["admission"]["admitted"] is False
    assert card["semantic"]["reason"] == "quote_not_verified"
    assert {f["rule_id"] for f in card["diagnostics"]} == {"BEV015", "BEV027"}
    assert card["review_queue"] == "needs_review"
    assert card["provenance"]["exact"] and "\n" in card["quote"]


@pytest.mark.parametrize(
    ("mode", "route"),
    [
        ("prefer_sentence_positions", "sentence_position"),
        ("hybrid_hazard_first", "ocr_tiebreaker"),
        ("pure_hazard", None),
        ("human_review", None),
    ],
)
def test_line_wrap_routes_and_clingen_contract(client, mode, route):
    data = payload(client, "registry-scan", 1, admission_mode=mode)
    card = evaluated(client, data)
    assert card["admission"]["route"] == route
    assert card["hazards"] == ["line_end_hyphenation"]
    assert any(f["rule_id"] == "BEV007" for f in card["diagnostics"])
    assert card["review_queue"] == "rejected"  # a pedigree alone lacks a classification record


def test_typed_quote_does_not_gain_positional_privileges(client):
    data = payload(client, "registry-scan", 1, admission_mode="prefer_sentence_positions")
    data.pop("first_sentence")
    assert evaluated(client, data)["admission"]["blocking"] == ["sentence_position_required"]


def test_no_human_approval_and_no_cross_request_state(client):
    data = payload(client, admission_mode="human_review")
    card = evaluated(client, data)
    assert not card["admission"]["admitted"] and card["admission"]["human_review"] == "pending"
    assert card["semantic"]["label"] == "unassessable"
    auto = {**data, "admission_mode": "hybrid_hazard_first"}
    with ThreadPoolExecutor(max_workers=2) as pool:
        result = list(pool.map(lambda _: evaluated(client, auto), range(2)))
    assert result[0] == result[1]
    assert result[0]["admission"]["route"] == "clean_text_layer"


@pytest.mark.parametrize("change", ["repeated", "rewrapped", "missing", "word_fragment"])
def test_unverified_quote_cannot_support_claim(client, change):
    data = payload(client)
    blocks = data["document"]["pages"][0]["blocks"]
    for b in blocks:
        b.pop("start")
    if change == "repeated":
        blocks[1]["text"] += " " + data["quote"]
    if change == "rewrapped":
        blocks[1]["text"] = blocks[1]["text"].replace("germline ", "germ-\nline ")
    if change == "missing":
        data["quote"] = "A quote that does not occur in this source."
    if change == "word_fragment":
        data["quote"] = "ermline"
    card = evaluated(client, data)
    assert card["provenance"]["block_span"] is None
    assert card["admission"]["admitted"] is False
    assert card["semantic"]["quote_verified"] is False
    assert "BEV017" in [r["rule_id"] for r in card["diagnostics"]]


def test_absent_typography_fails_closed(client):
    data = payload(client)
    del data["document"]["pages"][0]["blocks"][1]["superscripts"]
    assert "typography_not_recorded" in evaluated(client, data)["admission"]["blocking"]


def test_unicode_and_positional_duplicate(client):
    data = payload(client, admission_mode="prefer_sentence_positions", first_sentence=3)
    block = data["document"]["pages"][0]["blocks"][1]
    block["text"] = f"  🧬 Study.  {data['quote']}\n\n{data['quote']} "
    for b in data["document"]["pages"][0]["blocks"]:
        b.pop("start")
    card = evaluated(client, data)
    start = block["text"].rindex(data["quote"])
    assert card["provenance"]["block_span"] == [start, start + len(data["quote"])]
    assert card["admission"]["admitted"]


@pytest.mark.parametrize(
    "change", ["bbox", "offset", "duplicate_id", "block", "mode", "profile", "sentence", "blank"]
)
def test_invalid_input_is_422(client, change):
    data = payload(client)
    b = data["document"]["pages"][0]["blocks"][0]
    if change == "bbox":
        b["bbox"] = [0, 0, 999, 12]
    elif change == "offset":
        b["start"] = 200
    elif change == "duplicate_id":
        b["id"] = "findings"
    elif change == "block":
        data["block_id"] = "another"
    elif change == "mode":
        data["admission_mode"] = "bypass"
    elif change == "profile":
        data["profile"] = "/local/file.yaml"
    elif change == "sentence":
        data["first_sentence"] = 999
    else:
        data["quote"] = "    "
    assert client.post("/api/audit/evaluate", json=data).status_code == 422


def test_mcp_clients_and_adapter(client):
    config = client.get("/api/mcp/config").json()
    servers = json.loads(config["claude_desktop"])["mcpServers"]
    assert (
        tomllib.loads(config["codex_cli"])["mcp_servers"]
        == servers
        == json.loads(config["cursor"])["mcpServers"]
    )
    assert set(servers) == {"evidport", "bioai-evidence-validator"}
    project = load_project(servers["evidport"]["args"][-1])
    assert project["project_id"] == "workbench-local-library"
    data = payload(client)
    assert audit_evidence(AuditRequest.model_validate(data)).model_dump(mode="json") == evaluated(
        client, data
    )


def test_same_port_static_and_api(tmp_path):
    (tmp_path / "index.html").write_text("<title>Workbench</title>")
    (tmp_path / "demo-bundle.json").write_text('{"schema_version":1}')
    client = TestClient(create_app(tmp_path))
    assert client.get("/").text == "<title>Workbench</title>"
    assert client.get("/demo-bundle.json").json()["schema_version"] == 1
    assert client.get("/api/health").json()["status"] == "ok"
    assert client.get("/api/missing").status_code == 404


def test_store_match_cannot_verify_a_different_raw_occurrence(client):
    data = payload(client)
    data["quote"] = "RLT1 variant"
    block = data["document"]["pages"][0]["blocks"][1]
    block["text"] = "The ZRLT1 variant differs. The RLT1  variant segregates."
    target_start = block["text"].index("RLT1  variant")
    block["superscripts"] = [[target_start, target_start + 4]]
    for b in data["document"]["pages"][0]["blocks"]:
        b.pop("start")
    card = evaluated(client, data)
    # Must bind to "RLT1  variant" (catching its superscript), never to "ZRLT1 variant"
    assert card["provenance"]["block_span"] == [target_start, target_start + len("RLT1  variant")]
    assert not card["admission"]["admitted"]
    assert "superscript_position_lost" in card["admission"]["blocking"]

    # Ambiguous boundary-valid matches remain unlocated
    data2 = payload(client)
    data2["quote"] = "RLT1 variant"
    data2["document"]["pages"][0]["blocks"][1]["text"] = (
        "The RLT1 variant differs. The RLT1  variant segregates."
    )
    for b in data2["document"]["pages"][0]["blocks"]:
        b.pop("start")
    card2 = evaluated(client, data2)
    assert not card2["admission"]["admitted"]
    assert card2["provenance"]["block_span"] is None
    assert card2["semantic"]["reason"] == "quote_not_verified"


def test_locate_boundary_aware_and_collapsed_whitespace_spans(client):
    # Word-boundary superstring ("RLT10" vs "RLT1")
    data = payload(client)
    block = data["document"]["pages"][0]["blocks"][1]
    block["text"] = "The RLT10 allele was neutral. The RLT1 allele was associated with retinal thinning."
    data["quote"] = "The RLT1 allele was associated with retinal thinning."
    for b in data["document"]["pages"][0]["blocks"]:
        b.pop("start")
    card = evaluated(client, data)
    assert card["provenance"]["exact"] is True
    assert card["admission"]["admitted"] is True
    assert block["text"][slice(*card["provenance"]["block_span"])] == data["quote"]

    # Single-token word/numeric boundaries ("RLT1" next to "RLT10", "5" next to "15")
    short = payload(client, enable_semantic_support=False)
    short["document"]["pages"][0]["blocks"][1]["text"] = (
        "The RLT10 allele was neutral. The RLT1 allele was associated with retinal thinning."
    )
    short["quote"] = "RLT1"
    for b in short["document"]["pages"][0]["blocks"]:
        b.pop("start")
    short_card = evaluated(client, short)
    assert short_card["provenance"]["exact"] is True
    assert short_card["admission"]["admitted"] is True
    assert short["document"]["pages"][0]["blocks"][1]["text"][slice(*short_card["provenance"]["block_span"])] == "RLT1"

    num = payload(client, enable_semantic_support=False)
    num["document"]["pages"][0]["blocks"][1]["text"] = "Patient 15 was stable. Patient 5 improved."
    num["quote"] = "5"
    for b in num["document"]["pages"][0]["blocks"]:
        b.pop("start")
    num_card = evaluated(client, num)
    assert num_card["provenance"]["exact"] is True
    assert num_card["admission"]["admitted"] is True
    assert num["document"]["pages"][0]["blocks"][1]["text"][slice(*num_card["provenance"]["block_span"])] == "5"

    # Multi-line wrapped source matched by single-spaced quote
    wrapped = payload(client)
    wrapped_text = wrapped["quote"].replace("germline ", "germline\n")
    wrapped["document"]["pages"][0]["blocks"][1]["text"] = wrapped_text
    for b in wrapped["document"]["pages"][0]["blocks"]:
        b.pop("start")
    wrapped_card = evaluated(client, wrapped)
    assert wrapped_card["provenance"]["exact"] is True
    assert wrapped_card["admission"]["admitted"] is True
    assert wrapped_card["provenance"]["block_span"] == [0, len(wrapped_text)]


def test_evidence_scope_independent_of_claim(client):
    data = payload(client)
    data["claim"]["scope"] = ["taxon:10090"]
    card = evaluated(client, data)
    assert card["admission"]["admitted"] and card["review_queue"] == "rejected"
    assert "BEV005" in [f["rule_id"] for f in card["diagnostics"]]

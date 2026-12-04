<p align="center">
  <img src="docs/assets/hero-banner.svg" width="100%" alt="EvidPort: exact PDF provenance and an OCR gate cut human review by 57%. Every AI quote is tied to its source PDF page region. A web-tool agent reached only the abstract for 6 of 10 papers; EvidPort has no silent abstract fallback by design, its position-quoted gate held back 57% fewer sentences for a person than blanket OCR (27.7% to 11.9%), and all gates held 48 of 48 known or seeded defects.">
</p>

<p align="center">
  <a href="https://github.com/NingyuSUN/evidport/actions/workflows/ci.yml"><img src="https://img.shields.io/github/actions/workflow/status/NingyuSUN/evidport/ci.yml?branch=main&style=flat-square&label=CI&labelColor=03522D" alt="CI"></a>
  <a href="https://ningyusun.github.io/evidport/"><img src="https://img.shields.io/badge/live%20demo-interactive%20workbench-197A56?style=flat-square&labelColor=03522D" alt="Live interactive demo"></a>
  <a href="https://github.com/NingyuSUN/evidport/actions/workflows/workbench-ci.yml"><img src="https://img.shields.io/github/actions/workflow/status/NingyuSUN/evidport/workbench-ci.yml?branch=main&style=flat-square&label=Workbench%20CI&labelColor=03522D" alt="Workbench CI"></a>
  <a href="pyproject.toml"><img src="https://img.shields.io/badge/python-3.11%2B-197A56?style=flat-square&labelColor=03522D" alt="Python 3.11+"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-Apache--2.0-197A56?style=flat-square&labelColor=03522D" alt="License: Apache-2.0"></a>
</p>

<p align="center">
  <a href="https://ningyusun.github.io/evidport/"><b>Live Workbench</b></a> ·
  <a href="#30-second-quickstart"><b>Quickstart</b></a> ·
  <a href="#how-evidport-works"><b>How It Works</b></a> ·
  <a href="docs/OCR_HAZARD_GATE.md"><b>OCR Hazard Gate</b></a> ·
  <a href="docs/MCP_USAGE.md"><b>13-Tool stdio MCP</b></a> ·
  <a href="docs/LIMITATIONS.md"><b>Limitations</b></a>
</p>

**EvidPort** is a local provenance and transcription-screening layer for AI agents that cite scientific papers. Every quotation is bound to SHA-256-hashed PDF bytes, an exact page bounding box, and a recorded gate decision; across **4,549 body sentences from 11 PDFs**, its hazard-first gates held back **50–57% fewer sentences** for human review than blanket OCR (`27.72%` to `13.81%` / `11.91%`) while catching **48 of 48** known or seeded text-layer defects.

> [!TIP]
> **[Open the live interactive workbench](https://ningyusun.github.io/evidport/)** — zero backend, nothing to install. Inspect 48 recorded evaluations across three synthetic cases with source PDF pages, highlighted bounding boxes, and gate decisions side by side.

## Why EvidPort?

- **Zero silent abstract fallback.** Unacquired papers stay visible DOI download tasks—bibliographic metadata never poses as a quote (`6/10` raw web-agent abstract-only failures avoided in a sandboxed baseline).
- **Exact page, block, and sentence-span provenance.** Every citation (`evidence:cv_<sha>#b<n>`) addresses one PDF page bounding box and 1-based sentence span so agents quote by position rather than retyping.
- **Selective OCR only where PDF text layers are hazardous.** Clean text layers pass immediately; line-wrap splits use position/OCR tie-breaks; symbol-font unit swaps (`500 µl` stored as `500 ml`) and collapsed-control hazards route to a person (`48/48` defects held).

## Hybrid OCR Hazard Gate Results

<p align="center">
  <a href="https://ningyusun.github.io/evidport/"><img src="docs/assets/ocr-hazard-pipeline.svg" width="100%" alt="OCR hazard gate on 4,549 sentences from 11 scientific PDFs. Blanket OCR held back 27.7% for a person; hybrid hazard-first 13.8% with 83.3% fewer OCR calls; position-quoted 11.9% with 88.1% admitted and no OCR. All held 48 of 48 known or seeded defects. Click to open the live workbench."></a>
</p>

| Admission policy | Admitted without a person | Held back for a person | Sentences needing OCR | Defects held |
|---|---:|---:|---:|---:|
| Blanket OCR · `independent_reading` | 72.28% | 27.72% | 4,512 (99.19%) | 48/48 |
| Pure hazards · `pure_hazard` | 71.53% | 28.47% | 0 | 48/48 |
| **Hybrid hazard-first** · `hybrid_hazard_first` | **86.19%** | **13.81%** | 753 (16.55%) | 48/48 |
| **Position-quoted** · `prefer_sentence_positions` | **88.09%** | **11.91%** | 0 | 48/48 |

Measured across 4,549 body sentences from 11 scientific PDFs quoted as stored, plus 48 known or seeded text-layer defects in a separate 84-item benchmark (engineering transcription screening on a small sample, not clinical/scientific validation; see [OCR hazard gates](docs/OCR_HAZARD_GATE.md) · [Limitations](docs/LIMITATIONS.md)).

## 30-Second Quickstart

```sh
git clone https://github.com/NingyuSUN/evidport.git && cd evidport
python -m pip install -e '.[pdf]'                    # Python 3.11+, no model API, no GPU

evidport project --config examples/project.json sync --fetch
CIT=$(evidport --db data/evidence search 'sample size' | python -c "import json,sys; print(json.load(sys.stdin)[0]['citation'])")
evidport --db data/evidence show --citation "$CIT" --sentences
evidport --db data/evidence check --citation "$CIT" --sentences 2-3 --admission prefer_sentence_positions
```

`check` verifies the stored sentence span and returns a deterministic JSON verdict (`exit 0` when admitted; default `human_review` without `--admission` holds unapproved quotes at `pending_review`):

```json
{"admitted": true, "reason": "clean_text_layer", "admission_route": "clean_text_layer",
 "hazard_gate": {"mode": "prefer_sentence_positions", "codes": [], "blocking": []},
 "review_id": null, "scientifically_verified": false}
```

**13-tool local MCP in one line:** `python -m pip install -e '.[mcp,pdf]'` and configure `evidport-mcp --project-config examples/project.json` (offline stdio by default, zero self-approval tools; [MCP guide](docs/MCP_USAGE.md)).

<details>
<summary><b>Run the full FastAPI + React Workbench locally &amp; execute the test suite</b></summary>

```sh
python -m pip install -e '.[pdf,mcp,dev]' -r workbench/requirements.txt
(cd workbench/frontend && npm ci && npm run build)
python -m uvicorn --app-dir workbench/backend/src evidport_workbench.app:app --host 127.0.0.1 --port 8000
python -m pytest -q && python -m ruff check src tests && python tools/check_public_tree.py
```
</details>

## How EvidPort Works

| Stage | Core Modules | Deterministic Provenance Contract |
|---|---|---|
| **1 · Intake & No-Fallback Queue** | `acquisition.py`, `workflow.py`, `paper_cli.py` | Acquires full-text PDFs with SHA-256 receipts; unacquired papers stay explicit DOI download tasks—bibliographic abstracts never silently substitute for full text (`6/10` raw web-agent abstract failures avoided). |
| **2 · Immutable Store & Locators** | `store.py`, `adapters.py`, `quoting.py` | Pins original PDF bytes and versioned conversions, verifies complete FTS membership before every search, and addresses blocks via `evidence:cv_<sha>#b<n>` page bounding boxes and 1-based sentence spans. |
| **3 · Hazard & Selective OCR Gate** | `verification.py`, `triage.py`, `packets.py` | Blocks symbol-font unit swaps (`500 µl` stored as `500 ml`), collapsed-control character hazards across all gates, and unmapped glyphs; runs second-reading OCR only on flagged lines and renders hash-bound review packets. |
| **4 · stdio MCP & Web Workbench** | `mcp_server.py`, `memory.py`, `workbench/` | Exposes 13 read/check MCP tools with no approval endpoint, tracks hash-chained advisory pitfall notes, and aligns workbench `locate()` with `Store._match_starts` for exact page-region highlighting. |

## Documentation & Artifacts

| Resource | Entry Point |
|---|---|
| Interactive Workbench & Setup | [workbench/README.md](workbench/README.md) · [Live GitHub Pages Demo](https://ningyusun.github.io/evidport/) |
| OCR Hazard Gate & Second Reading | [docs/OCR_HAZARD_GATE.md](docs/OCR_HAZARD_GATE.md) · [docs/MACHINE_VERIFICATION.md](docs/MACHINE_VERIFICATION.md) |
| 13-Tool MCP & Agent Citation Rules | [docs/MCP_USAGE.md](docs/MCP_USAGE.md) · [docs/AGENT_USAGE.md](docs/AGENT_USAGE.md) |
| Project Workflow, Index & Caveats | [docs/PROJECT_WORKFLOW.md](docs/PROJECT_WORKFLOW.md) · [PROJECT_INDEX.md](PROJECT_INDEX.md) · [docs/LIMITATIONS.md](docs/LIMITATIONS.md) |

**Scope & License.** Admission certifies PDF transcription fidelity, not scientific truth; EvidPort is local/single-user and feeds [BioAI Evidence Validator](https://github.com/NingyuSUN/bioai-evidence-validator) for downstream claim policy. Core code is [Apache-2.0](LICENSE), `workbench/` is [MIT](workbench/LICENSE) (bundled validity profile Apache-2.0), and citation metadata is in [CITATION.cff](CITATION.cff).

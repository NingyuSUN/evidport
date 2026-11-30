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

**EvidPort** is a local evidence layer for AI agents that cite papers. Every quotation is tied to
the original PDF bytes, the exact page region and a recorded check; if that chain is missing, the
quotation is not admitted. On 4,549 sentences from 11 papers, its hazard-first gates left 50–57%
fewer sentences for a person than blanket OCR and still held all 48 known or seeded defects.

> [!TIP]
> **[Try the live interactive workbench →](https://ningyusun.github.io/evidport/)** One click, zero backend, nothing to install.
> The static demo replays 48 recorded evaluations on three synthetic cases, with the source page,
> the highlighted passage and the gate's decision side by side.

## Why EvidPort?

- **No silent abstract fallback.** A paper without acquired full text stays a visible DOI download
  task, and bibliographic metadata never becomes a quotation. In a sandboxed baseline, an agent
  with web tools alone reached only the abstract for 6 of 10 papers.
- **Exact page, block and sentence provenance.** Original bytes are hashed and identity-checked,
  every extraction is a pinned version, and a citation such as `evidence:CONVERSION_ID#BLOCK_ID`
  names one block with its page region. A quotation can be taken by sentence number, so nothing
  is retyped.
- **Hybrid OCR hazard gate.** A sentence with a clean text layer is admitted, a line-wrap hazard
  gets an OCR or position tie-break, and a glyph defect such as `500 µl` stored as `500 ml` goes
  to a person. The gate is opt-in; the default is human review.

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

Across 4,549 body sentences from 11 scientific PDFs, quoted as stored. Defects are 48 known or
seeded text-layer defects in a separate 84-item benchmark. These are engineering measurements of
transcription screening on a small sample, not scientific validation. Intervals, method and
caveats: [OCR hazard gates](docs/OCR_HAZARD_GATE.md) · [Limitations](docs/LIMITATIONS.md).

## 30-Second Quickstart

```sh
git clone https://github.com/NingyuSUN/evidport.git && cd evidport
python -m pip install -e '.[pdf]'                    # Python 3.11+, no model API, no GPU

# 1. Fetch and extract the example paper, then check a quotation by sentence number
evidport project --config examples/project.json sync --fetch
evidport --db data/evidence search 'sample size'
evidport --db data/evidence show  --citation 'evidence:CONVERSION_ID#BLOCK_ID' --sentences
evidport --db data/evidence check --citation 'evidence:CONVERSION_ID#BLOCK_ID' --sentences 2-3 \
  --admission prefer_sentence_positions

# 2. Launch the workbench locally (Node 22), then open http://127.0.0.1:8000/
python -m pip install -e . -r workbench/requirements.txt
(cd workbench/frontend && npm ci && npm run build)
python -m uvicorn --app-dir workbench/backend/src evidport_workbench.app:app --host 127.0.0.1 --port 8000
```

`check` answers with the decision and how it was reached (shortened):

```json
{"admitted": true, "reason": "clean_text_layer", "admission_route": "clean_text_layer",
 "hazard_gate": {"mode": "prefer_sentence_positions", "codes": [], "blocking": []},
 "review_id": null, "scientifically_verified": false}
```

Without `--admission`, the default `human_review` policy keeps a matching quotation
`pending_review` until a person approves it against the page. A paper that cannot be fetched is
listed as a download task: save the PDF in the inbox and run `sync` again
([project workflow](docs/PROJECT_WORKFLOW.md)).

**MCP in one line:** `python -m pip install -e '.[mcp,pdf]'`, then point your client at
`evidport-mcp --project-config examples/project.json` for 13 local stdio tools, offline by
default and with no approval tool. Setup: [MCP usage](docs/MCP_USAGE.md).

## Documentation & Scope

| Guide | Covers |
|---|---|
| [Workbench guide](workbench/README.md) | The inspector, live API, static demo, GitHub Pages, MCP setup |
| [OCR hazard gates](docs/OCR_HAZARD_GATE.md) | Sentence-scoped admission modes, selective OCR, the policy comparison |
| [MCP usage](docs/MCP_USAGE.md) | Client configuration, the 13 tools, from a DOI to a checked quotation |
| [Machine verification](docs/MACHINE_VERIFICATION.md) | The second reading, blocking reasons, measured accuracy |
| [Agent reading rules](docs/AGENT_USAGE.md) | How an agent should cite, and what it must not claim |
| [Limitations](docs/LIMITATIONS.md) | What admission means, what each number measures, operating constraints |
| [Project workflow](docs/PROJECT_WORKFLOW.md) | Configuration, manual intake, advisory memory, the validator contract |
| [Project index](PROJECT_INDEX.md) | Current status, validation records and history |

**Scope.** Admission is about transcription, not truth: an admitted quotation is in the pinned
original and passed the selected check, and whether it supports a claim is a separate question.
EvidPort is local and single-user, the store holds only the papers you declare, the measurements
are engineering validation on small samples, and the workbench demo uses synthetic cases. It
supplies the evidence side for
[BioAI Evidence Validator](https://github.com/NingyuSUN/bioai-evidence-validator), which decides
whether an AI-produced record may be used.

## Development and license

```sh
python -m pip install -e '.[pdf,mcp,dev]'
python -m pytest && python -m ruff check src tests
```

Code is [Apache-2.0](LICENSE). The workbench in `workbench/` carries its own
[MIT license](workbench/LICENSE), and its bundled validity profile stays Apache-2.0. Dependencies,
models and papers retain their own licenses. To cite EvidPort, use [CITATION.cff](CITATION.cff).

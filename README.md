<p align="center">
  <img src="docs/assets/logo.svg" width="112" alt="EvidPort logo">
</p>

<h1 align="center">EvidPort</h1>

<p align="center">
  <b>Traceable evidence for AI agents.</b><br>
  Every quotation an agent uses is tied to the original PDF, the exact page region and a recorded check.<br>
  If that chain is missing, the quotation is not admitted.
</p>

<p align="center">
  <a href="https://github.com/NingyuSUN/evidport/actions/workflows/ci.yml"><img src="https://github.com/NingyuSUN/evidport/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
  <a href="https://github.com/NingyuSUN/evidport/actions/workflows/workbench-ci.yml"><img src="https://github.com/NingyuSUN/evidport/actions/workflows/workbench-ci.yml/badge.svg" alt="Workbench checks"></a>
  <a href="pyproject.toml"><img src="https://img.shields.io/badge/python-3.11%2B-blue" alt="Python 3.11+"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-Apache--2.0-blue" alt="License: Apache-2.0"></a>
  <a href="docs/MCP_USAGE.md"><img src="https://img.shields.io/badge/MCP-local%20stdio%20server-19B5A5" alt="MCP: local stdio server"></a>
  <img src="https://img.shields.io/badge/runs-offline%20by%20default-0F2A43" alt="Runs offline by default">
</p>

<p align="center">
  <a href="#quickstart">Quickstart</a> ·
  <a href="#how-it-works">How it works</a> ·
  <a href="#use-it-from-an-ai-client">MCP</a> ·
  <a href="#fewer-quotations-for-a-person-to-check">Machine verification</a> ·
  <a href="#sentence-scoped-ocr-hazard-gates">Hazard gates</a> ·
  <a href="#interactive-provenance-workbench">Workbench</a> ·
  <a href="#documentation">Docs</a> ·
  <a href="#limits">Limits</a>
</p>

---

## Why

An AI agent that cites a paper can be wrong in three ways that look identical in its answer:

| What goes wrong | Example | What EvidPort does |
|---|---|---|
| The quotation is not in the paper | A fluent sentence the model composed | Matches the complete quotation against the pinned extraction; no match, no admission |
| It is in a different paper or file | A supplement, a preprint, a mislabelled PDF | Hashes the original bytes and checks the publication identity before any text is used |
| The extracted text is not what the page prints | `500 µl` stored as `500 ml`, `10⁻⁸` stored as `10-8` | Requires a check against the original page: by a person, or by an independent second reading |

Missing full text stays visible as a DOI download task. Bibliographic metadata never becomes a
quotation.

## Features

- **Acquisition with a paper trail.** DOIs or a bounded literature search become free-PDF candidates
  or a manual-download list. Every file is kept as original bytes with its SHA-256 and identity checks.
- **Pinned versions.** Each extraction is a version. A citation such as
  `evidence:CONVERSION_ID#BLOCK_ID` names one version and one block; newer versions never inherit
  older approvals. Main articles and supplements have separate identities.
- **Page locations.** Blocks carry their page and region, and a review packet puts the extracted
  text next to the rendered page.
- **A real admission gate.** A quotation is admitted only after a recorded human original-page
  review or, if you turn it on, when two independent readings of the page agree.
- **Hazard-first screening.** Opt-in sentence-scoped gates admit a sentence whose text layer shows
  no detected hazard, and keep OCR or a person for the sentences that need them.
- **A workbench you can open.** A React inspector puts the source page, the highlighted passage
  and the audit card side by side, against a local API or as a static demo with no backend.
- **Three ways in.** Python API, the `evidport` CLI, and an optional local MCP server for AI
  clients. All three share the same checks.
- **Local and offline by default.** No model API and no GPU. Network acquisition is an explicit switch.

## How it works

```mermaid
flowchart LR
    A["DOIs or<br/>bounded search"] --> B["Free PDF, or<br/>manual-download task"]
    B --> C["Original bytes<br/>SHA-256 + identity"]
    C --> D["Pinned extraction<br/>blocks + page regions"]
    D --> E{"Exact quotation<br/>check"}
    E -->|human original-page review| F["admitted"]
    E -->|two readings agree<br/>opt-in| F
    E -->|hazard gate clears the sentence<br/>opt-in| F
    E -->|anything else| G["pending_review<br/>with the reason"]
    F --> H["Agent or<br/>BioAI Evidence Validator"]
```

## Quickstart

Python 3.11+. Work in a local directory outside cloud-sync folders.

```sh
git clone https://github.com/NingyuSUN/evidport.git
cd evidport
python -m pip install -e '.[pdf]'
```

The distribution, Python package and CLI are all named `evidport`. Run the CLI as
`evidport` or `python -m evidport`. Existing scripts can keep using the `evidence-db`
command and `evidence_database` imports. Both package names resolve to the same
implementation modules.

Edit [examples/project.json](examples/project.json) to list your papers, then fetch and extract:

```sh
evidport project --config examples/project.json sync --fetch
evidport project --config examples/project.json status
```

Each run writes a receipt and a pending list (CSV, TSV and JSON) of papers that could not be
fetched. Save those PDFs in the configured inbox under the suggested filename and run `sync`
again without `--fetch`. Unknown files stay untouched.

Find a passage and check a quotation against it:

```sh
evidport --db data/evidence search 'sample size'
evidport --db data/evidence show  --citation 'evidence:CONVERSION_ID#BLOCK_ID'
evidport --db data/evidence check --citation 'evidence:CONVERSION_ID#BLOCK_ID' --quote 'Exact quotation'
evidport --db data/evidence show  --citation 'evidence:CONVERSION_ID#BLOCK_ID' --sentences
evidport --db data/evidence check --citation 'evidence:CONVERSION_ID#BLOCK_ID' --sentences 2-3
```

The last two take the quotation from the stored text by sentence position, so nothing typed can
differ from the source. A typed quotation that is not found comes back with the stored text it
corresponds to, if there is exactly one such place.

`check` answers with the decision and how it was reached (shortened here):

```json
{"admitted": true, "reason": "independent_reading_agreement", "admission_route": "independent_reading",
 "machine_verification": {"status": "agrees", "blocking": [], "engine": "tesseract"},
 "review_id": null, "scientifically_verified": false}
```

`evidport ... packet` builds the material for a human review; `check --inspect` tests text
presence only and never admits evidence. See [Project workflow](docs/PROJECT_WORKFLOW.md).

## Use it from an AI client

The optional MCP server exposes the same workflow to Claude, Codex or any MCP client as a local
stdio subprocess. Launch it with `evidport-mcp` or `python -m evidport.mcp_server`.
Existing clients can keep using `python -m evidence_database.mcp_server`.

```sh
python -m pip install -e '.[mcp,pdf]'
evidport-mcp --project-config examples/project.json
```

```json
{
  "mcpServers": {
    "evidport": {
      "type": "stdio",
      "command": "python",
      "args": ["-m", "evidport.mcp_server", "--project-config", "examples/project.json"],
      "env": {"PYTHONIOENCODING": "utf-8", "PYTHONUTF8": "1"}
    }
  }
}
```

| Area | Tools |
|---|---|
| Catalogue and DOI tasks | `evidport_papers_status`, `evidport_papers_pending` |
| Acquisition and extraction | `evidport_papers_discover`, `evidport_papers_acquire`, `evidport_papers_import`, `evidport_papers_convert` |
| Evidence | `evidport_evidence_search`, `evidport_evidence_get`, `evidport_evidence_check_quote`, `evidport_evidence_versions` |
| Review material and jobs | `evidport_evidence_prepare_review`, `evidport_job_status`, `evidport_job_cancel` |

Thirteen tools in all, plus four resource templates for blocks, continuation chunks, original
page images and review packets. The server is offline unless started with `--allow-network`, and
it has no human-approval tool: an agent cannot approve its own evidence. Follow
[MCP usage](docs/MCP_USAGE.md) for configuration and [agent reading rules](docs/AGENT_USAGE.md)
for how an agent should use what it retrieves.

## Fewer quotations for a person to check

A person reviewing a quotation checks one thing: that the extracted characters are the printed
ones. Most of that can be done by machine. With an OCR command configured, EvidPort reads every
paragraph a second time from the rendered page and admits a quotation when both readings agree
and the quoted characters touch no known text-layer defect, superscript or symbol-font letter.
Everything else stays with a person, with the reason stated.

```json
"verification": {"admission": "independent_reading", "ocr_command": ["tesseract"]}
```

Measured on 12 papers, 4,553 sentences of eight or more words:

| Sentences | Admitted without a person |
|---|---|
| All | **72.2%** |
| Without digits | 87.9% |
| With digits | 58.0% |

Agreement is not proof, so it was tested: all 3,144 sentences admitted under the first rules were
read a third time with an unrelated OCR engine, and 198 differing places were compared with the
rendered page. The text layer was right in 197. The one error, a Greek α extracted as `a` from a
publisher symbol font, led to the symbol-font rule, which also holds back cases such as µ
extracted as `m`.

This is off by default, never writes a review record and is always reported as
`independent_reading`, not as human review. The page comparison was made by an AI assistant, and
12 papers is a small sample. Details and limits: [machine verification](docs/MACHINE_VERIFICATION.md).

## Sentence-scoped OCR hazard gates

Reading every paragraph twice is the expensive way to find the few sentences with a text-layer
problem. The hazard gates start from the text layer: a sentence with no detected hazard is
admitted as `clean_text_layer`, and a second reading or a person is kept for the rest. Every mode
is opt-in, for a project or for one check, and needs the same exact match as before.

| `admission` | Clean sentence | Line-wrap hazard only | Glyph or typography defect |
|---|---|---|---|
| `pure_hazard` | Admitted | Human review | Human review |
| `hybrid_hazard_first` | Admitted | Admitted if the recorded OCR reading of the sentences agrees | Human review |
| `prefer_sentence_positions` | Admitted | Admitted if the caller selects the stored sentences by number | Human review |

```json
"verification": {"admission": "hybrid_hazard_first", "ocr_command": ["tesseract"]}
```

```sh
evidport --db data/evidence check --citation 'evidence:CONVERSION_ID#BLOCK_ID' \
  --sentences 2-3 --admission prefer_sentence_positions
```

Measured on 11 papers, 4,549 sentences of eight or more words, quoted as stored:

| Policy | Admitted without a person | Sentences needing OCR |
|---|---|---|
| Blanket OCR | 72.28% | 99.19% |
| Pure hazards | 71.53% | none |
| Hybrid hazard-first | **86.19%** | 16.55% |
| Position-quoted hazards | **88.09%** | none |

In a separate test of 84 items, all four policies held all 48 known or seeded defects. A gate
that skips the OCR comparison can still miss a substitution that leaves no detectable hazard,
such as a replaced digit. A recorded human approval, rejection or revocation takes precedence,
and an automatic admission writes no review record. Details and limits:
[OCR hazard gates](docs/OCR_HAZARD_GATE.md).

## Interactive provenance workbench

[`workbench/`](workbench/README.md) shows the chain from a claim to its passage on the page. A
page and bounding-box viewer sits next to an audit card with the EvidPort admission decision
under any of the gate modes above, the hazard codes, the BioAI Evidence Validator's rule findings
and its BEV027 semantic verdict. Each card exports to Markdown and JSON.

| Mode | What runs | Use it for |
|---|---|---|
| Live API | A FastAPI service on the `evidport` in this checkout, serving the React build on one port | Evaluating edited claims and quotations |
| Static demo | The same React build replaying 48 recorded evaluations, with no backend | GitHub Pages or any static file server |

The 48 cards cover three synthetic cases, two presets each, four admission modes and both
semantic-check settings. The live audit function produces them, and the workbench checks fail
when the checked-in bundle differs from a fresh export.

```sh
python -m pip install -e . -r workbench/requirements.txt
(cd workbench/frontend && npm ci && npm run build)
python -m uvicorn --app-dir workbench/backend/src evidport_workbench.app:app --host 127.0.0.1 --port 8000
```

Open http://127.0.0.1:8000/. For the static demo alone, skip the Python steps and serve
`workbench/frontend/dist/` with any static server. The
[Pages workflow](.github/workflows/pages.yml) deploys that directory to
https://ningyusun.github.io/evidport/ once GitHub Pages is enabled for the repository.

The cases, articles, genes and OCR readings are fictional. The workbench is not part of the
`evidport` wheel or source archive. Setup, architecture, the HTTP API and MCP configuration are
in the [workbench guide](workbench/README.md).

## Advisory pitfall memory and batch triage

Verbatim agreement does not prevent a reader from attributing an expansion cohort's denominator to a
primary GWAS or overlooking a table-versus-prose discrepancy. Curators can record non-citable
advisory reading notes in a separate append-only hash-chained ledger without altering `Store` or its
admission verdicts, scan conversions offline for the ~0.5% of sentences with OCR or character
defects, or import `BEV027`/`BEV028`/`BEV029` semantic findings from Validator reports:

```sh
evidport --db data/evidence scan
evidport --db data/evidence memory --memory-db data/memory import-validator report.json --dry-run
evidport --db data/evidence memory --memory-db data/memory add \
  --citation 'evidence:CONVERSION_ID#BLOCK_ID' --sentences 1-2 \
  --related-citation 'evidence:CONVERSION_ID#OTHER_BLOCK_ID' \
  --code numbers_denominators --actor curator --actor-kind human \
  --note 'Check expansion cohort size here against primary GWAS sample size in OTHER_BLOCK_ID.'
evidport memory --memory-db data/memory audit
```

Setting `"memory": "data/memory"` in `project.json` (non-nested with `store`, `queue`, `inbox` and
`runs`) surfaces matching notes and stateless `quote_hazards` read-only through `evidport-mcp`.

## With BioAI Evidence Validator

[BioAI Evidence Validator](https://github.com/NingyuSUN/bioai-evidence-validator) decides whether
an AI-produced record may be used. EvidPort supplies the evidence side: the validator binds the
PDF hash, publication identifier, exact citation and quotation, and opens the store read-only.

```sh
bioevidence validate record.json --profile literature-claim --evidence-library data/evidence
bioevidence validate record.json --profile literature-claim --evidence-library data/evidence --accept-independent-reading
```

The first command accepts only a recorded human review. The second also accepts machine-verified
quotations, recomputed by the validator itself. Through the validator's MCP consumer, citations
are retrieved from the server and checked again against the local library; protocol failures and
disagreements are rejected rather than trusted. See
[MCP usage](docs/MCP_USAGE.md#validate-a-proposed-record).

## Documentation

| Guide | Covers |
|---|---|
| [Project workflow](docs/PROJECT_WORKFLOW.md) | Project configuration, manual intake, resuming a sync |
| [MCP usage](docs/MCP_USAGE.md) | Client configuration, tools, the download-to-validator flow |
| [Agent reading rules](docs/AGENT_USAGE.md) | How an agent should cite, and what it must not claim |
| [Machine verification](docs/MACHINE_VERIFICATION.md) | The second reading, blocking reasons, measured accuracy |
| [OCR hazard gates](docs/OCR_HAZARD_GATE.md) | Sentence-scoped admission modes, selective OCR, the policy comparison |
| [Workbench guide](workbench/README.md) | The inspector, live API, static demo, GitHub Pages, MCP setup |
| [Project index](PROJECT_INDEX.md) | Current status, validation records and history |

## Development

```sh
python -m pip install -e '.[pdf,mcp,dev]'
python -m pytest
python -m ruff check src tests
evidport --db data/evidence audit
```

Tests cover synthetic identity mistakes, corrupted artifacts, stale versions, review and
revocation, workflow resumption and machine verification. Private papers, databases and model
weights are not part of the repository. The
[MCP acceptance summary](evaluation/mcp-local-20261111.json) records a separate real-paper
check on nine papers, three of them repeated through manual intake.

The workbench backend, exporter and frontend have their own checks, listed under
[Verification](workbench/README.md#verification) in the workbench guide. They run in the
`Workbench checks` workflow and do not change the library checks above.

## Limits

- **Admission is about transcription, not truth.** An admitted quotation is in the pinned original
  and was checked against its page. Whether it supports a claim is a separate question.
- **No coverage guarantee.** The store holds the papers you declare; an empty search does not show
  that no relevant paper exists.
- **Machine verification can share an error.** Two readings can be wrong the same way in a class
  not yet seen. Scanned pages without a text layer are not machine-verified.
- **Local, single-user.** Reviewer identity is self-declared. Hashes do not protect against an
  administrator rewriting the whole store. Read-only access supports SQLite DELETE mode; WAL mode
  is refused to avoid sidecar-file writes.
- **Engineering validation only.** The measurements here test retrieval and quotation checks. They
  are not a scientific accuracy benchmark or a measured reduction in hallucinations.
- **The workbench demo is synthetic.** A clear audit card reports the selected checks on a
  fictional page snapshot. It says nothing about a real paper.

## License and citation

Code: [Apache-2.0](LICENSE). The workbench in `workbench/` carries its own
[MIT license](workbench/LICENSE), and its bundled validity profile stays Apache-2.0.
Dependencies, models and papers retain their own licenses.
To cite EvidPort, use [CITATION.cff](CITATION.cff) (GitHub's "Cite this repository" button).

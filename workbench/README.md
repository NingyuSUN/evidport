# EvidPort Workbench

Inspect the chain from a biomedical claim to its exact passage on a source page. The React workbench pairs a page and bounding-box viewer with an audit card showing EvidPort’s transcription decision, the BioAI Evidence Validator’s rule findings, and its BEV027 semantic verdict. Each card exports to Markdown and JSON.

The workbench lives in `workbench/` of the [EvidPort repository](../README.md) and runs against the `evidport` library in the same checkout. Its admission modes are the library’s [sentence-scoped OCR hazard gates](../docs/OCR_HAZARD_GATE.md). The core `evidport` wheel and source archive do not include this directory.

| Path | Contents |
| --- | --- |
| `backend/` | FastAPI service, audit evaluator, MCP adapter, and tests |
| `frontend/` | React and Vite inspector, Vitest suite, and the recorded `public/demo-bundle.json` |
| `scripts/export_static_demo.py` | Regenerates the demo bundle through the live audit function |
| `examples/evidport-project.json` | Local EvidPort project used by the generated MCP configurations |

## Try the cases

Select a case, inspect the highlighted passage, and switch between **Text** and **Layout**. The examples, articles, genes, and OCR readings are synthetic. The two installed engines produce all admission decisions and findings.

| Case | What to inspect |
| --- | --- |
| Germline association | The RLT1 quote clears the hybrid gate and supports an association. Change the claim preset to examine a stronger interpretation. |
| Effect estimate | An odds ratio of **0.82** in the source becomes **1.82** in the claim. The quote clears transcription screening, while BEV027 reports a contradiction. Select **Source-aligned estimate** to correct the claim. |
| Registry transcription | A line break splits a word and the raised final digit in 10³ is flattened to 103. EvidPort returns `line_end_hyphenation` and `superscript_position_lost`. The second preset isolates a line wrap and includes a synthetic independent reading. Its pedigree assessment alone falls short of the ClinGen-style classification-record contract. |

**Live API** mode evaluates edited claims and verbatim quotes. **Static demo** mode replays 48 evaluations covering three cases, two presets per case, four admission modes, and both semantic-check settings. Page navigation, geometry inspection, checklists, client configuration and exports work in both modes.

## Quickstart

Use Python 3.11+ and Node 22. Run every command from the repository root. A provisioned environment can run the complete workbench offline.

```sh
.venv/bin/python workbench/scripts/export_static_demo.py
(cd workbench/frontend && npm run build)
.venv/bin/uvicorn --app-dir workbench/backend/src evidport_workbench.app:app --host 127.0.0.1 --port 8000
```

Open **http://127.0.0.1:8000/**. FastAPI serves the React build and JSON API on that port. For hot reload, run `npm run dev` in `workbench/frontend/` alongside Uvicorn. Vite proxies API requests to port 8000.

For a fresh checkout, provision the dependencies first. EvidPort is installed from the checkout. The service dependencies, the validator revision and the LinkML compiler versions used for the bundle are listed in [requirements.txt](requirements.txt).

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -e '.[mcp,dev]' -r workbench/requirements.txt
(cd workbench/frontend && npm ci)
```

The backend is used from the checkout and is not installed as a distribution. `--app-dir` and `PYTHONPATH=workbench/backend/src` put it on the import path.

### Static preview and GitHub Pages

The repository includes the generated bundle, so the static demo needs Node only. Build the frontend, then serve the output directory with any static HTTP server.

```sh
(cd workbench/frontend && npm run build)
python3 -m http.server 4173 --bind 127.0.0.1 --directory workbench/frontend/dist
```

Open **http://127.0.0.1:4173/**. Relative asset URLs support repository subpaths. On startup the app probes the same-origin API and loads the bundled results when the API is unavailable. A failed live preset evaluation also falls back to the corresponding recorded card. Custom edits require a successful live evaluation.

To publish, select **GitHub Actions** as the source under the repository’s Pages settings. The [Pages workflow](../.github/workflows/pages.yml) then runs for changes under `workbench/` on the default branch, and it can be started by hand. It calls [Workbench CI](../.github/workflows/workbench-ci.yml), which tests the engines and UI, confirms that the checked-in bundle matches a fresh export, and builds the assets. Only a build that passed is deployed, from `workbench/frontend/dist/`. For this repository the project site address is https://ningyusun.github.io/evidport/.

## Architecture

```mermaid
flowchart LR
  UI[React inspectors] -->|live request| API[FastAPI]
  API --> Eval[Audit evaluator]
  Eval --> Store[EvidPort Store.check]
  Store --> Gate[Exact location and hazard gate]
  Gate --> BEV[BEV validate_record and semantic support]
  BEV --> Card[Typed audit card]
  Card --> UI
  Export[Static exporter] --> Eval
  Card --> Bundle[demo-bundle.json]
  Bundle -->|static replay| UI
```

- **Provenance.** Each evaluation snapshots the supplied document JSON, ingests it in an isolated EvidPort store, and registers a conversion with physical page regions. The returned SHA-256 identifies the canonical UTF-8 JSON snapshot. Citations identify the conversion and block. Request-local stores are removed after evaluation. The same inputs reproduce their citations.
- **Coordinates.** Pages are one-based. Each page’s blocks are joined with two newline characters. Page and block offsets count Unicode code points and use half-open intervals `[start, end)`. Bounding boxes use `[x0, y0, x1, y1]` in points measured from the page’s top-left. The HTML text view reflows typography. The layout view plots the supplied geometry.
- **Admission.** The gate evaluates the sentences touched by the quote. The workbench also requires a unique verbatim span or explicitly selected sentence range. A missing or ambiguous span leaves the offsets null. Block-wide hazard advice is identified by `hazard_scope`. Omitted typography inventories trigger EvidPort’s missing-typography check. Explicit empty inventories record inspected, clear typography.
- **Validation.** A quote-specific grounder passes the admitted item ID to `validate_record(..., semantic_support=True)`. The validator checks the research-summary profile contract and evaluates claim support. BEV027 preserves upstream labels and reasons in JSON. The UI displays `unassessable` as **Uncertain**. The queue is clear only when the quote is admitted and the record passes the enabled checks.
- **Review scope.** Automatic admission screens transcription. Human review remains pending in these request-local stores. The ClinGen-style profile checks the evidence contract for a reported classification. A clear queue conveys the result of the selected checks on the supplied snapshot.

| Admission mode | EvidPort behavior |
| --- | --- |
| `human_review` | Requires an original-page human approval event. The demo supplies none. |
| `pure_hazard` | Allows clean, eligible text-layer passages. Flagged passages require review. |
| `hybrid_hazard_first` | Allows clean passages. An isolated line-wrap hazard can use an agreeing independent reading as a tiebreaker. |
| `prefer_sentence_positions` | A positional selection can clear an isolated line-wrap hazard. Other hazard codes still block admission. |

## HTTP API

| Method | Endpoint | Result |
| --- | --- | --- |
| GET | `/api/health` | Installed engine versions, capabilities, admission modes |
| GET | `/api/cases` | Case index |
| GET | `/api/cases/{case_id}` | Source pages, block offsets, layout, and selectable claim/quote pairs |
| POST | `/api/audit/evaluate` | Full audit card, source fingerprint, findings, queue and Markdown |
| GET | `/api/mcp/config` | Claude Desktop and Cursor JSON plus Codex CLI TOML |
| GET | `/openapi.json` | Request and response schemas |

Run a real evaluation against the live server with the case data as a starting point.

```python
import httpx

with httpx.Client(base_url="http://127.0.0.1:8000") as client:
    case = client.get("/api/cases/effect-estimate").raise_for_status().json()
    preset = case["presets"][0]
    request = {
        "document": case["document"],
        "profile": case["profile"],
        "block_id": preset["block_id"],
        "claim": preset["claim"],
        "quote": preset["quote"],
        "admission_mode": "hybrid_hazard_first",
        "enable_semantic_support": True,
    }
    card = client.post("/api/audit/evaluate", json=request).raise_for_status().json()
    print(card["semantic"]["reason"])  # ratio_direction
    print(card["markdown"])
```

Claims have subject, predicate, object, entity types, and scope. An explicit `first_sentence` and optional inclusive `last_sentence` select a stored sentence range. The submitted quote must match its raw text. Supply your own document using the same page/block contract. A block carries its own evidence type and scope tokens. An omitted evidence scope is recorded as unspecified. A block may include typography ranges and a recorded `independent_reading` with text, engine, and engine version. The service accepts inline source data. It performs local validation without fetching articles or running OCR.

### MCP setup

Open **MCP setup** to copy a configuration for the chosen client. Live snippets use the active interpreter and checkout paths. In the static preview, enter the absolute POSIX path of your EvidPort checkout. The static configurations assume a `.venv` at the repository root.

The EvidPort entry starts the library’s stdio server with the [included local project configuration](examples/evidport-project.json). The BioAI entry starts the workbench’s `audit_evidence` tool, a thin stdio adapter to the same source-grounded validator used by the API. Running either server requires the optional MCP SDK. Install it in a provisioned environment with `.venv/bin/python -m pip install -e '.[mcp]'`. UI inspection, exports, and HTTP audits work without it.

Temporary evaluation stores are created in `.workbench/tmp/` under the working directory and removed after each evaluation. `EVIDPORT_WORK_DIR` selects another scratch directory, and the generated MCP configurations set it to `workbench/.workbench/tmp`. The example project keeps its library in `workbench/.workbench/`. Git ignores both locations. `EVIDPORT_WORKBENCH_ROOT` points the service at another directory holding `frontend/dist/` and `examples/`.

## Verification

```sh
PYTHONPATH=workbench/backend/src .venv/bin/pytest workbench/backend/tests -q
.venv/bin/ruff check workbench/backend workbench/scripts
.venv/bin/mypy workbench/backend/src
.venv/bin/python workbench/scripts/export_static_demo.py
(cd workbench/frontend && npm test && npm run build)
```

Backend tests cover API contracts, real admission routes, semantic contradictions, profile requirements, Unicode offsets, concurrent evaluations, static serving, and byte-for-byte exporter reproducibility. Vitest exercises live and static interactions, source highlighting, rule badges, editing, geometry, client config, and both exports. Ruff reads [ruff.toml](ruff.toml) for this directory, and mypy reads `[tool.mypy]` in the root `pyproject.toml`. The library’s own tests run separately with `.venv/bin/pytest -q`.

These are engineering checks on synthetic sources. They are not human review of real evidence or scientific validation.

## License

Workbench code and original demo material in this directory use the MIT license. The bundled upstream gene–disease validity profile retains its Apache-2.0 license and attribution. The rest of the repository, including the `evidport` library, is Apache-2.0. [MIT license](LICENSE) · [Profile notice](backend/src/evidport_workbench/resources/NOTICE.txt) · [Repository license](../LICENSE)

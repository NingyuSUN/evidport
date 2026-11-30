# EvidPort project workflow and consumer integration

EvidPort joins acquisition, local intake and extraction without duplicating the evidence
store. It works offline unless `sync --fetch` is requested. The optional
[local MCP interface](MCP_USAGE.md) exposes the same project and review boundaries.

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

Each extraction is a version. A citation such as `evidence:CONVERSION_ID#BLOCK_ID` names one
version and one block; newer versions never inherit older approvals. Main articles and supplements
have separate identities. The Python API, the `evidport` CLI and the optional local MCP server
share the same checks.

## Configure and resume

Start with [examples/project.json](../examples/project.json). Required fields are `schema: 1`,
`project_id`, separate `store`, `queue`, `inbox`, `runs` directories, and a nonempty `papers` list.
Relative paths resolve from the configuration file's directory. Keep private configurations
in ignored `data/` or `artifacts/`, outside the four managed directories.

Each paper has a `metadata` object with a DOI, PMID or provider-specific record identifier.
Use the bibliographic title and retain its provenance. Optional paper fields are:

| Field | Purpose |
|---|---|
| `file` | An explicit local original; no ambiguous filename matching |
| `sha256` | Expected bytes of that file; mismatch prevents intake |
| `conversion_id` | An explicit existing conversion of the verified original |

An optional top-level `verification` object configures an independent OCR reading and whether
agreement may admit a quotation; see [machine verification](MACHINE_VERIFICATION.md).

`metadata.document_id` preserves an existing local document identifier. The `role` distinguishes
main articles and supplements; a supplement needs a distinct `attachment_id`. A selected
conversion must belong to the exact source revision and must not be failed. There is no
automatic "latest is best" selection policy.

```sh
evidport project --config data/project.json sync --fetch
evidport project --config data/project.json status
```

The backward-compatible `evidence-db` command accepts the same arguments.

Sync registers declared candidates, optionally attempts free PDF locations, checks explicit
files, imports matching inbox files and parses acquired originals. `--no-parse` defers new
parsing. No configuration field executes arbitrary commands or starts external services.
Repeated sync retains an existing successful or partial conversion. For deliberate reparsing,
use `convert` and select its returned conversion ID. New versions never inherit prior reviews.

## Manual download loop

Each run creates `result.json` and a fresh `pending/` directory under `runs`. The table includes
DOI/PMID, title, exact suggested filename and reason:

- `need_pdf`: obtain the original and save it to `inbox` as `paper_<id>.pdf`.
- `verify_downloaded_file`: bytes are already retained, but identity needs examination.

Run `sync` without `--fetch` after adding files. Inputs are never moved or deleted. Unknown
inbox files remain untouched. Pending exports include only the configured project's papers,
even when projects share a queue.

Identity checking is conservative: it compares frontmatter titles/identifiers, recognizes
limited repository cover sheets and rejects reference-only or supplement matches. Scans,
short titles and conflicts can remain pending. A general human identity-adjudication interface
is not implemented; a successful older OCR run is not an automatic identity approval.

## Individual acquisition commands

```sh
evidport --db data/evidence papers --queue data/acquisition discover --provider europepmc --query 'endometrial receptivity' --max-results 100
evidport --db data/evidence papers --queue data/acquisition resolve --doi 10.1126/science.aay6690
evidport --db data/evidence papers --queue data/acquisition fetch --all --parse
evidport --db data/evidence papers --queue data/acquisition pending --out artifacts/pending-001
evidport --db data/evidence papers --queue data/acquisition import-pdf --paper PAPER_ID --pdf paper.pdf --parse
```

Europe PMC and Crossref supply metadata; DOI resolution may add available PDFs from the PMC
cloud dataset. Institution-specific links can be registered with source, version and access
evidence. The implementation does not crawl every repository or guarantee complete retrieval.
Free access is not necessarily an open redistribution license. Missing links and network errors
are not proof of a paywall. Saved query, provider, time, hashes, counts, caps and errors document
the search scope, not relevance or completeness. Provider query syntax may differ.

## Find, check and review a quotation

```sh
evidport --db data/evidence search 'sample size'
evidport --db data/evidence show  --citation 'evidence:CONVERSION_ID#BLOCK_ID'
evidport --db data/evidence check --citation 'evidence:CONVERSION_ID#BLOCK_ID' --quote 'Exact quotation'
evidport --db data/evidence show  --citation 'evidence:CONVERSION_ID#BLOCK_ID' --sentences
evidport --db data/evidence check --citation 'evidence:CONVERSION_ID#BLOCK_ID' --sentences 2-3
```

The last two take the quotation from the stored text by sentence position, so nothing typed can
differ from the source. A typed quotation that is not found comes back with the stored text it
corresponds to, if there is exactly one such place. `check` answers with the decision and how it
was reached; see [machine verification](MACHINE_VERIFICATION.md#what-a-result-says) and the
[OCR hazard gates](OCR_HAZARD_GATE.md) for the opt-in admission modes.

`evidport ... packet` builds the material for a human review, and `review` appends the decision.
`check --inspect` tests text presence only and never admits evidence.

## Validator contract

[BioAI Evidence Validator](https://github.com/NingyuSUN/bioai-evidence-validator) decides whether
an AI-produced record may be used. EvidPort supplies the evidence side: the validator binds the
PDF hash, publication identifier, exact citation and quotation, and opens the store read-only.
Install both in the same environment, then:

```sh
bioevidence validate record.json --profile literature-claim --evidence-library data/evidence
bioevidence validate record.json --profile literature-claim --evidence-library data/evidence --accept-independent-reading
```

The first command accepts only a recorded human review. The second also accepts machine-verified
quotations, recomputed by the validator itself. Through the validator's MCP consumer, citations
are retrieved from the server and checked again against the local library; protocol failures and
disagreements are rejected rather than trusted. See
[MCP usage](MCP_USAGE.md#validate-a-proposed-record).

The adapter is optional and separate from the validator's older embedded archive option.
No unpublished package is silently downloaded from an index.

| Validator field | Bound library value |
|---|---|
| `source_artifacts[].sha256` | Exact original PDF SHA256 |
| `source_artifacts[].uri` | DOI/PMID/PMCID confirmed in acquisition receipts |
| `source_artifacts[].title` | Title consistent with frozen metadata |
| `evidence_items[].locator` | `evidence:<conversion_id>#<block_id>` |
| `evidence_items[].extracted_text` | Exact quotation with scientific symbols and precision |

The adapter opens the store read-only. Missing identity, unreviewed or revoked quotations and
corruption produce explicit findings, even when another grounder reports a match. Historical
imports lacking sufficiently bound identity receipts remain review-required. Retraction metadata
is read from pinned responses, not refreshed invisibly during validation.

Quote review concerns extraction, not scientific truth. Domain interpretation and contradictory
evidence remain the consumer's responsibility. Enabling this adapter changes no historical
benchmark result and supplies no measured agent hallucination rate.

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

## Operations

Exit `0` means the requested operation completed under its contract; `1` is an input/execution
error; `2` means pending work, a current failure or partial parsing. Inspect `result.json` rather
than interpreting `2` as failure of every input. Runs are sequential and single-user, with new
receipts instead of overwritten history.

Read-only stores refuse WAL mode because SQLite can create or modify `-wal`/`-shm` on a nominally
read-only connection. The ordinary store uses DELETE mode. No global agent configuration,
background scheduler, remote deployment or human approval is created by these commands.

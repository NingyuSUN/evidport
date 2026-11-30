# Limitations and scope

What EvidPort checks, what its published numbers measure, and where it stops. The
[README](../README.md) keeps the short version. Each guide keeps the detail for its own topic;
this page collects the caveats in one place.

## What admission means

- **Transcription, not truth.** An admitted quotation is present in the pinned original and passed
  the selected check against its page. Whether it supports a claim is a separate question:
  context, entailment and scientific support are not assessed, and `scientifically_verified` is
  always `false`.
- **The route is part of the answer.** `admission_route` is `human_review` for a recorded
  original-page review, `independent_reading` when the text layer and an OCR reading agree, and
  `clean_text_layer`, `ocr_tiebreaker` or `sentence_position` under the hazard gates. A machine
  route is never reported as human review and writes no review record.
- **People take precedence.** A recorded human approval, rejection or revocation overrides every
  automatic route. New originals and new extraction versions do not inherit earlier approvals.
- **Automation is opt-in.** The default policy is `human_review`: a matching quotation without a
  recorded review stays `pending_review`. Each machine route is switched on for a project or for
  one check.
- **Presence is not admission.** `check --inspect` tests text presence only. A search hit or an
  MCP excerpt is a candidate, not evidence.

## What the headline numbers measure

The figures on the README banner and in the gate comparison are engineering measurements on small
samples. They are not a scientific accuracy benchmark and not a measured reduction in
hallucinations.

| Figure | What was measured | Sample |
|---|---|---|
| 60% abstract-only | Papers for which an agent with web tools alone reported reaching only the abstract | 6 of 10 papers, one agent, one run each |
| 0% silent abstract fallback | A design property checked by tests, not a sampled rate | Synthetic tests |
| 27.7% → 13.8% → 11.9% held back | Sentences left for a person under blanket OCR, hybrid hazard-first and position-quoted admission | 4,549 sentences, 11 PDFs |
| −83.3% OCR calls | Sentences needing a second reading: 4,512 under blanket OCR, 753 under hybrid | Same 4,549 sentences |
| 48/48 defects held | Known or seeded text-layer defects kept away from automatic admission | 84-item benchmark |
| 72.2% admitted by agreement | Sentences admitted by blanket OCR agreement in the earlier measurement | 4,553 sentences, 12 papers |

**The abstract-only baseline.** On 2026-11-26 one command-line coding agent, restricted to its
built-in web search and fetch tools and run in a sandbox with an empty home directory, was given
the citation of each of 10 papers and asked to copy cued sentences from the full text. It reported
`abstract_only` access for 6 papers and `full_text` for 4. This is one agent with one run per
paper, the access level is the agent's own report, and the copied sentences were not scored for
this figure. The run records are private and are not part of this repository. The figure shows
that the gap exists for these papers. It is not an estimate for agents or papers in general.

**No silent abstract fallback.** A paper whose full text has not been acquired has availability
`metadata_only`. It has no source, it is not searchable, it cannot be converted, and it stays a
download task with its DOI link. Bibliographic metadata never becomes a quotation, a citation or
a page number. This does not mean EvidPort obtains the full text: acquisition tries free
locations only, so a paywalled paper remains a visible task until someone supplies the PDF.

**The gate comparison.** The 2026-11-27 audit quoted 4,549 body sentences of at least eight words
exactly as stored, from 11 scientific PDFs, with Tesseract 5.5.4. Intervals come from 5,000
paper-cluster bootstrap resamples and are wide, for example 80.70–91.01% admitted under the
hybrid policy. Eleven papers from a few publishers is a small sample. When a quotation is retyped
instead of selected by position, the audit's simulation admits fewer: 51.26% under blanket OCR,
62.30% under hybrid and 82.41% under position quoting. The audit estimated OCR need per sentence
from recorded readings, while production OCR runs per paragraph region, so the saving in engine
runs will differ. Full table: [OCR hazard gates](OCR_HAZARD_GATE.md#experimental-provenance-and-results).

**The defect benchmark.** The separate 84-item benchmark holds 48 known or seeded defects (Greek
and micro symbol-font substitutions, control and glyph defects, flattened superscripts) and 36
controls. All four policies held all 48. Seeded defects cover the classes the detector already
knows. A gate that admits without an OCR comparison can still miss a substitution that leaves no
detectable hazard, such as a replaced ASCII digit or a dropped negation.

## OCR and machine verification

- **Agreement is not proof.** Two readings can be wrong in the same way. One such case was found:
  a Greek α extracted as `a` from a publisher symbol font and read as `a` by Tesseract as well.
  The symbol-font rule now holds that class back, but classes not yet seen can remain.
- **The accuracy check was made by an AI assistant.** On 12 papers, 198 differing places among
  the admitted sentences were compared with the rendered page, and the text layer was right in
  197. A human reviewer did not make that comparison; 157 look-alike differences and the
  punctuation-only ones were not compared at all.
- **Some correct text still goes to a person.** OCR misreads superscripts and some symbols, so
  quotations that include them are held even when the text layer is right. Missing or malformed
  typography records also hold a sentence, including on older conversions that lack them.
- **Not machine-verified.** Scanned pages without a text layer are not read by the baseline
  conversion. Tables, rotated pages and page-only locations are not machine-verified. Pages are
  read with the English Tesseract model.
- **Bounded numbering.** Sentence-numbering advice is suppressed for blocks above the MCP limit of
  20,000 characters.

Details: [machine verification](MACHINE_VERIFICATION.md#limits) and
[OCR hazard gates](OCR_HAZARD_GATE.md).

## Acquisition, identity and coverage

- **No coverage guarantee.** The store holds the papers you declare. An empty search does not
  show that no relevant paper exists, and returned candidates do not establish search
  completeness or relevance.
- **Free locations only.** Acquisition does not crawl every repository or guarantee retrieval. A
  missing link or a network error is not proof of a paywall, and free access is not an open
  redistribution license.
- **Identity checks are conservative.** Scans, short titles and conflicts can stay pending, and
  there is no general interface for a person to adjudicate identity. Degree-record wording is
  recognised in Japanese and Chinese only, and a paper whose first page has a line beginning
  "Supplementary information" is refused as a supplement, which has been a wrong refusal once.

## Operating constraints

- **Local and single-user.** Reviewer identity is self-declared. Hashes do not protect against an
  administrator rewriting the whole store. Runs are sequential, and this is not a tested
  multi-user service.
- **Storage.** Work in a local directory outside cloud-sync folders. The store uses SQLite DELETE
  mode; read-only access refuses WAL mode to avoid sidecar-file writes.
- **Network.** Nothing reaches the network unless you ask for it: `sync --fetch`, the individual
  `papers` acquisition commands, or an MCP server started with `--allow-network`. A tool call
  cannot enable networking.
- **MCP.** The server has no human-approval or revocation tool, so an agent cannot approve its own
  evidence. Local stdio keeps the library on the host, but an AI client may send returned text or
  images to its model provider. A newly configured desktop client needs its own tool-discovery
  check.
- **Advisory memory.** Notes guide attention. They are not citable, do not block admission and do
  not evaluate claims.
- **Runtime.** Python 3.11 or later; CI runs Python 3.12 and 3.14. Existing scripts can keep the
  `evidence-db` command and `evidence_database` imports, which resolve to the same modules.

## Workbench and live demo

- **The demo is synthetic.** The cases, articles, genes and OCR readings are fictional. A clear
  audit card reports the selected checks on a fictional page snapshot and says nothing about a
  real paper.
- **Static replay.** The hosted demo replays 48 recorded evaluations (three cases, two presets
  each, four admission modes, both semantic-check settings) with no backend. Edited claims and
  quotations need the live API, run locally.
- **Hosting.** The page at https://ningyusun.github.io/evidport/ is the static build that the
  [Pages workflow](../.github/workflows/pages.yml) deploys from the default branch after the
  workbench checks pass, once GitHub Pages is enabled for the repository. The same build runs
  locally with Node only; see the [workbench guide](../workbench/README.md#static-preview-and-github-pages).
- **Packaging.** The workbench is not part of the `evidport` wheel or source archive. It carries
  its own MIT license inside this Apache-2.0 repository, and its dependencies are version ranges
  with the validator pinned by commit, not a lock file.

## Validation status

The repository's tests use synthetic originals, fake OCR readings and generated PDFs. Private
papers, databases and model weights are not part of it. The
[MCP acceptance summary](../evaluation/mcp-local-20261111.json) records a separate real-paper
check on nine papers, three of them repeated through manual intake, with known-positive queries
and historical provider metadata. Automated checks are not human review of real evidence and not
scientific or clinical validation. Round-by-round records are in the
[project index](../PROJECT_INDEX.md).

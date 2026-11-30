# Sentence-scoped OCR hazard gates

EvidPort projects can opt into automatic transcription screening by sentence. The
default remains `human_review`. All policies require a boundary-valid exact match
against the archived text, with the existing whitespace tolerance. A recorded
human approval still takes precedence, and a rejection or revocation holds the
quotation. Automatic admissions leave `review_id` empty and
`scientifically_verified` false. They record no review event.

## Admission modes

| `admission` | Clean sentence | Line-wrap hazard only | Detected glyph or typography defect |
|---|---|---|---|
| `human_review` (default) | Human review | Human review | Human review |
| `independent_reading` (blanket OCR) | Require OCR agreement on the quote | Require OCR agreement on the quote | Human review when the quote touches the defect |
| `pure_hazard` | `clean_text_layer` | Human review | Human review |
| `hybrid_hazard_first` | `clean_text_layer` | `ocr_tiebreaker` if the full sentence range agrees with recorded OCR | Human review |
| `prefer_sentence_positions` | `clean_text_layer` | `sentence_position` if the caller selects the stored sentences by number | Human review |

The hazard modes operate on located text paragraphs with valid typography records
and no block extraction issues. A partial typed quote is screened using all the
sentences it touches. When a typed quote occurs more than once in the block,
select its occurrence by position. The selected sentences use the same one-based
numbering as `show --sentences`. A range includes both endpoints. The recorded
quotation is always the stored wording, including any line-wrap hyphen. For
example, the stored string `instru- ment` can be selected by sentence number
even when a reader would type `instrument`. An exact typed version still needs
position selection to clear a line-wrap hazard in `prefer_sentence_positions`.

The detector localizes line-end and soft hyphens, suspicious control or invisible
characters, unmapped glyphs, detached diacritics, and known patterns of missing word
spaces. It maps superscript and symbol-font spans from the original block to
whitespace-collapsed offsets. Those spans catch cases such as flattened exponents
or a micro sign extracted as `m` in a unit. Ordinary numbers, units, punctuation,
and correctly encoded ligatures can pass. Missing or malformed typography holds
the sentence for review, including on older conversions that lack those records.

Hybrid OCR uses the baseline region reader. It renders a paragraph once when any
of its sentences has a line-wrap hazard alone. The check uses the reading stored
in the conversion. For comparison, it folds whitespace, line-wrap hyphens,
ordinary dash and quote styles, and standard ligatures. It preserves other
numeric and letter distinctions. When the reading is absent, fails, or differs,
an affected hybrid quotation stays pending. Existing blanket readings can also
supply the tie-breaker.

## CLI and library

```bash
evidport show --citation "$CITATION" --sentences
evidport check --citation "$CITATION" --sentences 2-3 --admission prefer_sentence_positions

EVIDPORT_OCR_COMMAND='["tesseract"]' evidport convert \
  --backend baseline --source "$SOURCE_ID" --ocr-scope hazard_tiebreaker
evidport check --citation "$NEW_CITATION" --sentences 2 --admission hybrid_hazard_first
```

Use the citation from the conversion that contains the reading. `--inspect`
continues to check quote presence only. The existing `--accept-independent-reading`
flag selects blanket OCR agreement.

```python
from evidport.quoting import sentences
from evidport.verification import compute_quote_hazards

block = store.get(citation)["block"]
span = sentences(block["text"])[1]  # second sentence, collapsed-text offsets
hazards = compute_quote_hazards(block, span=span)
result = store.check(citation, first_sentence=2, admission="prefer_sentence_positions")
```

`compute_quote_hazards` returns sorted `codes` and the `prefer_sentence_positions`
hint. The half-open `span` localizes codes. Omitting the span preserves the
existing block-wide advisory output. `evidport.memory.compute_quote_hazards`
also accepts the optional span. `run_baseline(..., ocr_scope="hazard_tiebreaker")`
enables selective OCR collection. Both package names expose the same APIs.

An exact quote checked under a hazard mode includes `hazard_gate` with the
selected mode, hazard codes, candidate route, and blocking reasons. See `admitted`
and `admission_route` for the final decision after applying review history.
`machine_verification` carries the OCR comparison result when the hybrid route
uses it. Position-only admission requires no OCR engine or stored reading.

## Project configuration and MCP

Set the project policy in `verification`. For hybrid mode with selective OCR,
use the existing Tesseract-compatible command hook.

```json
"verification": {
  "admission": "hybrid_hazard_first",
  "ocr_command": ["tesseract"]
}
```

For OCR-free admission use `"verification": {"admission": "prefer_sentence_positions"}`
with no OCR command or `EVIDPORT_OCR_COMMAND` environment setting. Project sync
and MCP conversion can create a new version when a configured command needs to
supply readings. A blanket policy with a configured command requests blanket
readings again if the selected unpinned conversion only has selective readings.
Originals, prior conversions, and review events are retained.

Call `evidport_evidence_get` with `sentences: true`, then call
`evidport_evidence_check_quote` with `citation`, `first_sentence`, and optionally
`last_sentence`. The server uses the project policy. The `quote_hazards` field in
MCP remains the block-level reading advice. For exact quotations, the opt-in
`hazard_gate` field describes the scoped decision. Numbering advice is suppressed
for blocks above the MCP numbering limit of 20,000 characters.

## Experimental provenance and results

The 2026-11-27 semantic OCR audit compared the gate policies on 4,549 extracted
body sentences of at least eight words from 11 scientific PDFs. The audit used
Tesseract 5.5.4 and computed admission intervals from 5,000 paper-cluster bootstrap
resamples. These figures come from the audit's `OCR_HAZARD_REPORT.md`,
`evaluate_ocr_hazards.py`, and `ocr_hazard_metrics.json`.

| Experimental policy | Stored-text admissions (95% cluster CI) | Holdback | Simulated agent admissions | Sentences requiring OCR |
|---|---:|---:|---:|---:|
| Blanket OCR | 3,288/4,549 (72.28%, 65.53–78.90%) | 27.72% | 51.26% | 4,512 (99.19%) |
| Pure, sentence-scoped hazards | 3,254/4,549 (71.53%, 62.80–79.59%) | 28.47% | 62.30% | 0 |
| Hybrid hazard-first | 3,921/4,549 (86.19%, 80.70–91.01%) | 13.81% | 62.30% | 753 (16.55%) |
| Position-quoted hazards | 4,007/4,549 (88.09%, 82.36–92.58%) | 11.91% | 82.41% | 0 |

Hybrid and position-quoted routing reduced holdbacks by 50.20% and 57.02%
relative to blanket OCR, respectively. The audit estimated OCR need per sentence
from previously recorded readings. Production OCR runs per paragraph region,
and its conversion receipts record blocks read and failed. The agent rates use
simulated retyping and positional selection. Production requires explicit
positions to clear ambiguous typed matches and position-mode line wraps.

The separate N=84 benchmark contained 48 known or seeded defects and 36 controls.
All four experimental policies held 48/48 marked defects (100%), covering Greek
and micro symbol-font substitutions, control and glyph defects, and flattened
superscripts. Of the 36 controls, blanket OCR admitted 29, pure hazards 24,
hybrid 36, and position quoting 36 when using stored text or positions. Admission
without an OCR comparison can miss ordinary-looking text-layer substitutions without
a detectable hazard, such as a replaced ASCII digit or a dropped negation.
The offline production tests exercise exact matching, detected extraction
defects, and OCR disagreement on the hybrid tie-breaker. The rates describe
this experiment. Scientific support and human review require separate evidence.

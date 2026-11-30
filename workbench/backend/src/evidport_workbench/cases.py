"""Fictional source material written for this workbench. Each page is a text snapshot."""

from .models import Block, Case, Claim, Document, OCRReading, Page, Preset


def paragraph(key: str, label: str, text: str, y: int) -> Block:
    return Block(
        id=key,
        label=label,
        text=text,
        bbox=(54, y, 558, y + 84),
        scope=["taxon:9606"],
        superscripts=[],
        symbol_font_spans=[],
    )


def document(
    key: str, title: str, collection: str, authors: str, blocks: list[Block], supplement: str
) -> Document:
    return Document(
        id=key,
        title=title,
        collection=collection,
        authors=authors,
        edition="Vol. 08 · 2026",
        retrieved_at="2026-10-14T00:00:00Z",
        pages=[
            Page(number=1, blocks=blocks),
            Page(number=2, blocks=[paragraph("appendix", "Supplementary notes", supplement, 192)]),
        ],
    )


def demo_cases() -> list[Case]:
    q1 = "The RLT1 germline variant was associated with retinal thinning in humans."
    c1 = Claim(
        subject="The RLT1 germline variant", predicate="associated_with", object="retinal thinning"
    )
    d1 = document(
        "SYN-0241",
        "Germline variation and retinal thinning in a family cohort",
        "Journal of Synthetic Genetics",
        "M. Ito, A. Reyes & L. Chen",
        [
            paragraph(
                "background",
                "Background",
                "Familial retinal thinning was observed across three generations. We examined the "
                "segregation of a rare RLT1 allele using paired genotype and retinal imaging data.",
                210,
            ),
            paragraph(
                "findings",
                "Results",
                "Imaging was available for all twelve participants. "
                + q1
                + " The association persisted after adjustment for age at examination.",
                316,
            ),
            paragraph(
                "interpretation",
                "Interpretation",
                "The pedigree supports a genotype–phenotype association. Replication in unrelated "
                "families is needed to establish the extent of this relationship.",
                440,
            ),
        ],
        "Retinal thickness was measured by masked readers at a fixed eccentricity. "
        "The analysis included six carriers and six non-carriers from one extended pedigree.",
    )
    q2 = "The VNX2 allele was associated with nocturnal tremor in humans (OR 0.82)."
    c2 = Claim(
        subject="The VNX2 allele", predicate="associated_with", object="nocturnal tremor (OR 1.82)"
    )
    d2 = document(
        "SYN-0318",
        "Allele-specific odds of nocturnal tremor in a matched cohort",
        "Annals of Synthetic Epidemiology",
        "S. Okafor, J. Vale & R. Shah",
        [
            paragraph(
                "design",
                "Study design",
                "Investigators compared allele frequencies across matched "
                "case and control groups. Tremor was assessed using overnight accelerometry.",
                210,
            ),
            paragraph(
                "estimate",
                "Adjusted estimate",
                q2 + " Matching variables were retained in the conditional logistic model.",
                316,
            ),
            paragraph(
                "limits",
                "Limitations",
                "The effect estimate was sensitive to the definition of onset. "
                "Residual population structure could influence the observed association.",
                440,
            ),
        ],
        "The reference group comprised participants without the allele. The reported odds ratio used "
        "the same reference group in the discovery and sensitivity analyses.",
    )
    q3 = "The panel recorded a limited clas-\nsification using a frequency threshold of 103 per million."
    q4 = "The family register described co-segre-\ngation across two generations."
    b3 = paragraph(
        "transcript",
        "Registry transcription",
        q3 + " Original glyph positions were retained in the layout inventory.",
        316,
    )
    digit = q3.index("103") + 2
    b3.evidence_type = "classification_record"
    b3.superscripts = [(digit, digit + 1)]
    c3 = Claim(
        subject="SYNMX1",
        predicate="limited",
        object="familial motor delay",
        subject_type="gene",
        object_type="disease",
        scope=["taxon:9606", "inheritance:autosomal_dominant"],
    )
    d3 = document(
        "SYN-0426",
        "A registry assessment of familial motor delay",
        "Synthetic Gene Validity Register",
        "H. Ames & the Registry Working Group",
        [
            paragraph(
                "scope",
                "Classification",
                "The panel assigned limited evidence to the human SYNMX1 "
                "relationship with familial motor delay under dominant inheritance.",
                210,
            ),
            b3,
            paragraph("pedigree", "Pedigree notes", q4 + " Additional kindreds were unavailable.", 440),
        ],
        "The scanned register includes raised numerals and words divided at line endings. "
        "The classification applies to the dominant pedigree only.",
    )
    for page in d3.pages:
        for block in page.blocks:
            block.scope = ["taxon:9606", "inheritance:autosomal_dominant"]
    d3.pages[0].blocks[0].evidence_type = "classification_record"
    pedigree = d3.pages[0].blocks[2]
    pedigree.evidence_type = "evidence_assessment"
    pedigree.independent_reading = OCRReading(
        text=q4.replace("-\n", ""), engine="synthetic-fixture", engine_version="1"
    )
    return [
        Case(
            id="germline-variant",
            title="Germline association",
            category="Variant curation",
            accent="green",
            profile="literature-claim",
            document=d1,
            presets=[
                Preset(
                    id="reported", label="Reported association", block_id="findings", claim=c1, quote=q1
                ),
                Preset(
                    id="causal",
                    label="Causal interpretation",
                    block_id="findings",
                    claim=c1.model_copy(update={"predicate": "contributes_to"}),
                    quote=q1,
                ),
            ],
        ),
        Case(
            id="effect-estimate",
            title="Effect estimate",
            category="Semantic conflict",
            accent="rose",
            profile="literature-claim",
            document=d2,
            presets=[
                Preset(
                    id="transcribed",
                    label="Transcribed estimate",
                    block_id="estimate",
                    claim=c2,
                    quote=q2,
                ),
                Preset(
                    id="corrected",
                    label="Source-aligned estimate",
                    block_id="estimate",
                    quote=q2,
                    claim=c2.model_copy(update={"object": "nocturnal tremor (OR 0.82)"}),
                ),
            ],
        ),
        Case(
            id="registry-scan",
            title="Registry transcription",
            category="OCR hazard",
            accent="amber",
            profile="gene-disease-validity",
            document=d3,
            presets=[
                Preset(
                    id="exponent",
                    label="Typed numeric excerpt",
                    block_id="transcript",
                    claim=c3,
                    quote=q3,
                ),
                Preset(
                    id="position",
                    label="Pedigree by sentence",
                    block_id="pedigree",
                    claim=c3,
                    quote=q4,
                    first_sentence=1,
                ),
            ],
        ),
    ]

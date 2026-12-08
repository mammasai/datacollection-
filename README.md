# DZ-I2S — Algerian Arabic–French Image-to-Structured-Data Dataset (v1.0)

**Subject 20 — Multimodal Image-to-Structured-Data Dataset**

Computer Vision Dataset Collection Projects 2026–2027  
Department of Computer Science  
University of Echahid Hamma Lakhdar – El Oued

**Supervisor:** Dr. Mohammed Anouar Naoui

**Students:**
- Mamma Sai
- Zineb Benaceur
- Derouich Tohfatelouiheb

**Academic Year:** 2026–2027  
**Dataset Version:** v1.0 — 19 November 2026

---

## 1. Project Overview

DZ-I2S is an Algerian Arabic–French Image-to-Structured-Data dataset containing **300 original images** of charts, tables, fictional forms and diagrams written in Arabic, French or both.

Each image is paired with the exact structured data from which it was generated (gold JSON exported at generation time).

The dataset includes:
- Line-level text annotations with pixel bounding boxes and 4-point quadrilaterals.
- Chart marks and values.
- Table cells and their spans.
- Form fields and checkbox states.
- Diagram nodes and edges.
- A structural hierarchy.
- Verified question–answer pairs.

The same content is also available in two derived subsets:
- **60 degraded scan-like images**, simulating changes in image quality.
- **60 simulated phone captures**, incorporating perspective, bending, lighting variations, blur and other camera-like effects.

These phone captures are synthetic and must not be confused with real photographs.

## 2. Dataset Statistics

| Category | Description |
|---|---|
| Families | Chart: 120 (bar, grouped bar, horizontal bar, line, pie); Table: 70; Form: 60; Diagram: 50 |
| Languages | Arabic: 120; French: 92; Bilingual Arabic/French: 88 |
| Direction | 208 RTL images |
| Numerals | Western and Arabic-Indic digits (٠١٢…) |
| Number formats | French: `12 345,6`; Arabic: `12,345.6` and `١٢٬٣٤٥٫٦` |
| Text annotations | 7,504 text lines (bbox + quadrilateral) |
| Chart annotations | 1,050 chart marks |
| Table annotations | 1,907 table cells |
| Form annotations | 400 fields and 160 checkboxes |
| Diagram annotations | 407 nodes and 382 edges |
| Question–answer pairs | 599 verified QA pairs |

## 3. Dataset Construction and Methodology

The original project idea and scientific direction were proposed by the supervisor, Dr. Mohammed Anouar Naoui.

The three students carried out the project implementation, including coding, dataset construction, annotation preparation, quality checks, experiments, analysis and report preparation.

The dataset was constructed using a seeded Python generator. The generated values represent fictional Algerian-flavoured topics, including agricultural production, rainfall, university enrolment and prices in Algerian Dinars.

Each generated record was rendered as an HTML/SVG page using a browser engine. The corresponding structured data was exported at generation time to provide exact ground truth.

All generated annotations were verified through automated scripts and visual inspection.

## 4. Annotation and Quality Assurance

The dataset contains a unified annotation structure covering:
- Gold JSON and data tables.
- OCR text lines with bounding boxes and quadrilaterals.
- Chart marks and values.
- Table cells with row and column spans.
- Key–value form fields.
- Checkbox states.
- Diagram nodes and edges.
- Structural hierarchy.
- Question–answer pairs with evidence references.

### Automated Verification

The submitted dataset was checked through:
- Byte-identical regeneration of gold JSON.
- DOM text equality.
- Pixel-geometry value recovery.
- Question–answer recomputation.
- Arithmetic verification.
- Text clipping detection.
- Overlap detection.
- Duplicate detection.
- Independent OCR evaluation.

The reported results include:
- 300/300 byte-identical regeneration checks.
- 6,225/6,225 text strings verified.
- 1,050/1,050 chart mark values recovered.
- Maximum geometric recovery error: 0.009 px.
- 84/84 pie percentage checks.
- 20/20 invoice arithmetic checks.
- Zero clipped-text images.
- Zero exact image/content duplicates.

### Human Visual Review

A stratified subset of 60 images (20% of the original dataset) was visually reviewed by the student team against the corresponding gold annotations.

The review covered:
1. Rendering correctness.
2. Text legibility.
3. Agreement between visible values and ground-truth data.
4. Structural consistency.
5. Question–answer correctness.

The review was performed by the students using the visual overlay tool. No AI-generated visual review is claimed, and no inter-annotator agreement statistic is reported.

## 5. OCR Evaluation

Tesseract OCR was used to evaluate text recognition under different acquisition conditions.

The evaluation covered clean images, degraded scans and simulated phone captures.

For 16 samples available in all three versions, the reported mean Character Error Rate (CER) was:

| Image condition | Mean CER |
|---|---:|
| Clean images | 0.0953 |
| Degraded images | 0.3274 |
| Simulated phone captures | 0.2972 |

These results illustrate how image acquisition conditions affect OCR performance, particularly for Arabic text.

The evaluation measures one OCR engine and should not be interpreted as a general comparison of all OCR systems.

## 6. Rights and Data Origin

All dataset content is original and fictional.

The dataset does not use real administrative records, personal information or photographs of people.

No real photographs were collected for the v1.0 release. The phone-capture subset consists entirely of simulated images.

The proposed dataset licence is CC BY 4.0, and the code licence is MIT, subject to department approval.

## 7. AI Usage Declaration

AI tools were used only in a supporting and consultative capacity.

Their use was limited to:
- Organizing and structuring ideas.
- Discussing possible approaches and clarifying selected project steps.
- Providing language assistance, especially English translation and academic phrasing.

AI tools were not used to implement the project's code, generate the dataset, conduct the experiments, perform the visual review or produce the research results.

All technical decisions, implementation, verification, interpretation and submitted content remain the responsibility of the student authors.

The complete chronological record of AI interactions and prompts is maintained in:

`ai_prompts/`

## 8. Quick Start

Run the following commands from the project root directory:

```bash
# Rebuild the dataset and run all validation checks
bash run_all.sh

# Validate the existing frozen files only
python scripts/validate.py

# Display all annotation boxes and gold JSON for one sample
python scripts/show_sample.py DZI2S_000015

# Display a compact human-readable gold summary
python scripts/gold_summary.py DZI2S_000015
```

The complete pipeline takes approximately 15 minutes, with OCR being the most time-consuming stage.

## 9. Project Directory Structure

```text
DZ-I2S/
│
├── data/
│   ├── originals/
│   │   ├── images/
│   │   ├── sources/
│   │   └── html/
│   │
│   └── derived/
│       ├── degraded/
│       ├── simulated_capture/
│       └── captured/
│
├── annotations/
│   ├── labels.jsonl
│   ├── derived_labels.jsonl
│   ├── simulated_capture_labels.jsonl
│   ├── annotation_schema.json
│   ├── annotator_guidelines.md
│   └── layout/
│
├── metadata/
│
├── scripts/
│
├── quality/
│   ├── qc_report.md
│   ├── human_review_sheet.csv
│   └── OCR studies
│
├── documentation/
│   ├── dataset_card.md
│   ├── protocol
│   ├── related datasets
│   ├── rights
│   └── sources
│
├── report/
│   ├── LaTeX source
│   └── report.pdf
│
├── ai_prompts/
│   ├── prompt_history.md
│   └── AI usage declaration
│
├── presentation/
│   └── final_slides.pdf
│
├── run_all.sh
├── LICENSE-or-ACCESS.md
└── README.md
```

## 10. Honest Status of v1.0

- [x] 300 original images generated and rendered.
- [x] Gold JSON and annotations constructed.
- [x] Automated validation and quality checks completed.
- [x] 60 degraded images generated.
- [x] 60 simulated phone captures generated.
- [x] Human visual review of the 60-image subset completed by the student team.
- [x] OCR evaluation conducted using Tesseract.
- [ ] Real printed-and-photographed image collection — not completed in v1.0.

**Important:** Simulated phone captures are not real photographs. Real printed-and-photographed samples are reserved for a possible future dataset version.

## 11. References and Additional Documentation

For detailed information, consult:

- `documentation/dataset_card.md`
- `quality/qc_report.md`
- `documentation/annotator_guidelines.md`
- `documentation/related_datasets.md`
- `ai_prompts/prompt_history.md`
- `report/report.pdf`

**Access and licence:** See `LICENSE-or-ACCESS.md`.

---

**DZ-I2S — Version 1.0**

University of Echahid Hamma Lakhdar – El Oued  
Department of Computer Science  
Academic Year 2026–2027

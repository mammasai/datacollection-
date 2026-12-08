# Collection protocol — DZ-I2S

## 1. Sampling plan (planning target: 300 samples, handbook Subject 20)

| Family | Subtypes (count) | Total |
|---|---|---|
| Chart | bar_vertical 30, bar_grouped 20, bar_horizontal 20, line 30, pie 20 | 120 |
| Table | simple_table 35, hierarchical_table (2-level header, colspan/rowspan) 35 | 70 |
| Form | registration_form 20, invoice 20, request_form 20 | 60 |
| Diagram | org_tree 25, flowchart (with decision + loop) 25 | 50 |

Languages are cycled inside every subtype as ar, fr, ar-fr (target 40/30/30 %). Arabic-only samples use
Arabic-Indic digits with probability 0.3. Visual factors are sampled independently per sample: 5 colour
themes, width 760–1000 px, font size 12–15 px, gridlines, printed values vs. axis-only reading, legend
position (top/bottom/side), table borders/zebra/total row, form one- or two-column layout, node shape.

## 2. Content generation (`scripts/generate_sources.py`)
- Seeded (`seed = 2026`; each sample has its own derived seed) so the gold can be regenerated exactly.
- Topics are Algerian and Saharan in flavour (date production by variety and wilaya, rainfall, temperature,
  electricity, prices in DA, enrolment, pass rates, administrative procedures), but **every number is random**.
- Derived quantities are computed, never typed: pie percentages, table totals, means, invoice
  HT / VAT 19 % / TTC, QA answers.
- Exact content duplicates are rejected at generation (verified again by `deduplicate.py`).

## 3. Rendering (`scripts/render.py`)
- Each source is converted to one self-contained HTML page (SVG for plots and diagrams), saved in
  `data/originals/html/`, and rasterised by headless Chromium at device scale 1 with the DejaVu fonts.
- RTL samples are mirrored: categories right-to-left, value axis on the right, horizontal bars grow left.
- Every annotated element carries `data-role`/`data-ref`; the browser reports its box
  (`getBoundingClientRect`) and, for SVG, a 4-point quad from the element's transform matrix.

## 4. Derived degraded subset (`scripts/make_derived.py`)
20 % of each subtype (60 images): scale 0.72–0.92, rotation ±2.5°, Gaussian blur 0.3–1.1 px, noise
σ 2–7, brightness 0.88–1.06, JPEG quality 35–65. Boxes are re-projected through the stored affine
matrix; quads are transformed exactly. Derived samples inherit the parent's split.

## 5a. Simulated phone captures (done, `scripts/make_simulated_captures.py`)
Real photographs could not be taken in the available time. For the 60 capture-plan IDs we simulate a phone
photograph of a print: page on white paper over a synthetic table, perspective warp (keystone 1.5 / 7 / 14 % for
frontal / oblique_15 / oblique_30, rotation ±4°), page bend (curved / handheld), lighting (daylight gradient + glare,
indoor lamp cast + vignette, low light ×0.58 + noise, mixed cast + shadow band), Gaussian and motion blur, JPEG 78–92.
The forward mapping is stored; quads are projected exactly and bboxes are envelopes of projected outlines.
These images are labelled `simulated_capture` and are never called photographs.

## 5b. Real printed-and-photographed subset (optional, not done in v1.0)
`metadata/capture_plan.csv` lists 60 IDs (5 per subtype) and a planned condition for each:

| Condition | lighting | angle | surface |
|---|---|---|---|
| 1 | daylight | frontal | flat |
| 2 | indoor_lamp | frontal | flat |
| 3 | low_light | frontal | handheld |
| 4 | daylight | oblique_30 | curved |
| 5 | mixed | oblique_15 | handheld |

Procedure: print in colour on A4 at 100 % scale → place on a plain table (no personal objects, no faces,
no screens, no windows showing the street) → photograph with a phone, whole page visible → copy to
`data/derived/captured/raw/<ID>_C1.jpg` (git-ignored) → add a row to `metadata/capture_log.csv`
(`device_code` is a code such as `PHONE_A`, never a phone number or owner name) → run
`python scripts/register_captures.py` (strips EXIF/GPS, writes `captured_labels.jsonl`).
Values, text, structure and QA transfer from the parent; boxes do not.

## 6. Splits
Deterministic hash of (subtype, ID): 70 / 15 / 15 % train/val/test. Derived, simulated and captured images
always share their parent's split (no leakage of the same content across splits).

## 7. Six-week schedule

| Week | Work | Evidence |
|---|---|---|
| 1 | Related-dataset comparison, schema, generator design | related_datasets.md, annotation_schema.json |
| 2 | Pilot: 20 charts with gold JSON, second-person review, gate | pilot IDs DZI2S_000001–020, review notes |
| 3 | Full generation + rendering, incremental checks | ≥ 40 % of target, counts in acquisition_summary.csv |
| 4 | Degraded subset, simulated captures (real photographs optional) | simulated_capture_labels.jsonl |
| 5 | Visual audit of the 20 % subset (done by an AI model in v1.0), fixes, deduplication | ai_review_sheet.csv, ai_review_fixes.md |
| 6 | Freeze v1.0, validate, report, slides | checksums, report.pdf, final_slides.pdf |

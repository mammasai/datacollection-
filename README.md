# DZ-I2S — Algerian Arabic–French Image-to-Structured-Data Dataset (v1.0)

**Subject 20 — Multimodal Image-to-Structured-Data Dataset**
Computer Vision Dataset Collection projects 2026–2027, Department of Computer Science,
University of Echahid Hamma Lakhdar – El Oued. Supervisor: Dr. Mohammed Anouar Naoui.
Students: **Mamma Sai**, **Zineb Benaceur**, **Derouich Tohfatelouiheb**.

DZ-I2S contains **300 original images** of charts, tables, fictional forms and diagrams written
in Arabic, French or both, each paired with the **exact structured data it was generated from**
(gold JSON exported at generation time), line-level text with pixel boxes and 4-point quads,
mark/cell/field/node boxes, a structure hierarchy and verified question–answer pairs.
The same content also exists as **60 degraded scan-like images** and **60 simulated phone
captures** (perspective, bending, lighting, blur — synthetic, *not* real photographs).

| | |
|---|---|
| Families | chart 120 (bar, grouped bar, horizontal bar, line, pie) · table 70 · form 60 · diagram 50 |
| Languages | Arabic 120 · French 92 · bilingual Arabic/French 88 (208 right-to-left) |
| Numerals | Western and Arabic-Indic (٠١٢…) digits; French `12 345,6` and Arabic `12,345.6` / `١٢٬٣٤٥٫٦` formats |
| Annotations | gold JSON · data table · 7 504 text lines (bbox + quad) · 1 050 chart marks · cells with spans · fields · checkboxes · graph nodes/edges · 599 QA |
| Automated verification | regeneration, DOM text equality, pixel-geometry value recovery, QA re-computation, arithmetic, clipping, overlap, duplicates, OCR audit |
| Visual review | 60-image stratified subset (seed 2026) reviewed **by the three student authors** against the gold annotations using the overlay tool; the work was divided between them (30 / 20 / 10 images), so no inter-annotator agreement is reported — see `quality/` |

Full card: `documentation/dataset_card.md`. Measured quality: `quality/qc_report.md`.

## Quick start

```bash
bash run_all.sh                              # rebuild everything and validate (≈ 15 min, OCR dominates)
python scripts/validate.py                   # validate the frozen files only
python scripts/show_sample.py DZI2S_000015   # overlay of all boxes + gold JSON for one sample
python scripts/gold_summary.py DZI2S_000015  # compact human-readable gold
```

## Layout

```
data/originals/{images,sources,html}        PNG, gold JSON, exact rendered page
data/derived/degraded/                      60 degraded JPGs (parent-linked)
data/derived/simulated_capture/             60 simulated phone captures (synthetic)
data/derived/captured/                      real photographs, if registered later (EXIF stripped)
annotations/labels.jsonl                    one record per original sample
annotations/derived_labels.jsonl            degraded subset (boxes re-projected)
annotations/simulated_capture_labels.jsonl  simulated captures (quads projected exactly)
annotations/layout/                         raw DOM measurements used to build the labels
annotations/annotation_schema.json          JSON Schema of every record
annotations/annotator_guidelines.md         review criteria and conventions
metadata/                                   manifest, checksums, acquisition summary, capture plan/log
scripts/                                    generator, renderer, QC, validation, statistics, studies
quality/                                    qc_report.md, visual review sheet + fixes, OCR studies, double-review audit sheet (empty)
documentation/                              dataset card, protocol, related datasets, rights, sources
report/                                     LaTeX source + report.pdf
ai_prompts/                                 chronological AI prompt history + usage declaration
presentation/final_slides.pdf
```

## Honest status of v1.0

- [x] 300 originals generated, rendered, annotated and automatically verified
- [x] 60 degraded + 60 simulated-capture derivatives
- [x] Visual review of the 20 % audit subset — **by the student authors** (work divided between them, no inter-annotator agreement)
- [ ] Independent double review of the same images by two reviewers (sheet and agreement script ready, not done)
- [ ] Real printed-and-photographed images (protocol and script ready, not done)

## AI use

AI tools were used only in a supporting and consultative capacity (organizing ideas, discussing
selected steps, English translation and academic phrasing, and general feedback on results).
They were not used to implement the code, generate the dataset, run the experiments or perform
the visual review. Details: `ai_prompts/ai_usage_declaration.md`.

Access and licence: see `LICENSE-or-ACCESS.md`.

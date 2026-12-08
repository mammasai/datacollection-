# Related datasets and the measurable gap

The comparison sources below were consulted on 2026-12-02 from their papers / official pages.
They are used for **comparison only**; no sample from them is included in DZ-I2S.
Sizes are those reported by the authors.

## Comparison worksheet (handbook §4.1)

| Field | ChartQA (Masry et al., ACL Findings 2022) | PlotQA (Methani et al., WACV 2020) | KITAB-Bench (Heakl et al., ACL Findings 2025) | **DZ-I2S (this work)** |
|---|---|---|---|---|
| Collection year & geography | 2021–22; charts curated from 4 web sources (Statista, Pew, Our World in Data, OECD) | 2019; synthetic plots of real World Bank/open-data tables (1960–2016) | 2024–25; Arabic documents, mix of existing datasets, manual PDFs and LLM-assisted synthetic data | 2026–27; El Oued, Algeria; original renders + student photographs of prints |
| Modality & capture | Clean chart images (web) | Clean rendered plots | Scans, PDFs, photos and rendered charts/diagrams | Clean renders + 60 programmatic degradations + 60 printed-and-photographed (planned) |
| Task & annotation unit | Chart QA; data tables for part of the charts | Chart QA (template questions); bounding boxes of plot elements | 9 tasks incl. OCR, table recognition, chart→dataframe/JSON, diagram→JSON, VQA | image→JSON for 4 families; line text + quad; mark/cell/field/node boxes; hierarchy; QA |
| Language / categories | English; bar, line, pie | English; bar, line, dot-line | Arabic; 9 domains, 36 sub-domains, 21 chart types | Arabic, French and bilingual Arabic/French; 12 subtypes (charts, tables, forms, invoices, org trees, flowcharts) |
| Ground-truth verification | Human QA via crowdsourcing; T5-generated QA partially validated | Values known from source tables; templated QA | Mixed: inherited labels, manual annotation, LLM-assisted generation with review | Gold exported at generation; DOM-measured boxes; automated render checks; OCR audit; 2-reviewer human audit with κ |
| Size & access | 20,882 charts; 9,608 human + 23,111 generated questions; public GitHub | 224,377 plots; 28.9 M QA; public | 8,809 samples; public (project page) | 300 originals + 60 degraded + 60 photographed; private repository, CC BY 4.0 proposed |
| Precise, measurable gap | No Arabic, no RTL, no forms; values only for part of the charts | English only; templated; no tables/forms/diagrams | Arabic only (no French/bilingual), no Algerian/Maghreb locale conventions, gold for synthetic parts partly LLM-generated | see below |

## Gap claimed (to be confirmed by the supervisor at the week-2 gate)

1. **Language and locale**: none of the three provides *French* and *Arabic–French bilingual*
   structured images together with **Maghreb conventions** (Algerian month names جانفي/فيفري/جويلية/أوت,
   DZD amounts, VAT 19 %, Arabic-Indic digits ٠–٩ with ٫/٬ separators, French `12 345,6`).
2. **Mirrored RTL geometry**: in DZ-I2S every RTL chart is actually mirrored (category order
   right-to-left, value axis on the right, horizontal bars growing leftward). This tests whether a
   model reads axis direction instead of assuming left-to-right.
3. **Exact, complete gold for every pixel element**: values are exported at generation and every
   text line, mark, cell, field, checkbox and graph node carries a browser-measured box
   (rotated text also has a 4-point quad); value recovery from geometry is verified to < 0.01 px.
4. **Paired acquisition conditions**: the same structured source appears as a clean render, a
   degraded scan-like image and a real phone photograph of a print, allowing measurement of the
   effect of capture conditions with identical ground truth.

**What we do not claim**: DZ-I2S is much smaller than all three; its content is synthetic and its
QA is template-based; it is not a benchmark leaderboard and no model was evaluated on it.

## Other related resources (context)
- FigureQA (Kahou et al., 2018) and DVQA (Kafle et al., 2018): synthetic chart QA, English.
- FUNSD (Jaume et al., 2019): 199 scanned English forms with entity and link labels.
- DocVQA (Mathew et al., 2021): question answering on English document images.
- CAMEL-Bench (2025): Arabic multimodal benchmark (handbook reference for Arabic VLM evaluation).

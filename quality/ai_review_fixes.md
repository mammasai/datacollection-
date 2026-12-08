# AI visual review — findings and fixes (2026-12-02)

**Who reviewed**: an AI model (Claude Opus 5.5), at the students' request, stating that the
supervisor allowed it. **This is not a human review** and is never reported as one; the
`human_review` field and `reviewed_sample_ids.csv` stay empty for the human audit.

**What**: the 60 IDs of the documented 20 % stratified audit subset (seed 2026). Each image was
viewed at full resolution next to a compact print of its gold (`scripts/gold_summary.py`) and
scored on the five criteria of `annotations/annotator_guidelines.md`.
Pass 1 = images v1.0-rc1. Pass 2 = the same IDs after the fixes below.
Sheet: `ai_review_sheet.csv`; summary: `ai_review_results.json`.

All pass-1 failures had **passed every automated check**: they are problems of readability,
semantics or question design that pixel/DOM checks cannot see.

| Fix | Problem found (example) | Change | Scope |
|---|---|---|---|
| F1 | Faculty SNV containing Mathematics/Physics (000062, 000252) | each faculty draws only plausible departments; root node widened | all 25 org trees regenerated |
| F2 | value labels in light series colours, crossed by lines (000063, 000076) | labels in text colour with a background halo | all charts with printed values |
| F3 | Arabic form values in a thin fallback serif, small (000122, 000278) | Arabic values rendered in DejaVu Sans | all forms |
| F4 | "difference between avril and août" answered −6.8 (000152) | question asks for the gap (écart / مقدار الفرق), answer is absolute | all difference QA |
| F5 | rotated labels squeezed the plot to ~150 px (000153) | plot area never below 300 px | charts with rotated labels |
| F6 | mixed AR/FR rotated label broke parentheses (000153) | Arabic and French lines rotated separately | bilingual rotated labels |
| F7 | values not printed but QA asked for 444.2 exactly (10 samples) | numeric QA carries `exact_from_image=false` and a 2 %-of-axis tolerance; arg-max/min questions too close to rank fall back to sum | all charts without printed values |
| F8 | bilingual flowchart showed only "لا" while gold is "لا / Non" (000202, 000239) | both languages printed above the arrow | bilingual flowcharts |
| F9 | February warmer than June in a temperature table (000228, 000289) | seasonal curve (January coldest, July hottest) + noise | temperature tables |
| F10 | colon at the start of the French line ":Date" (000249, 000267) | no colon on bilingual keys | bilingual forms |
| F11 | three crossing lines with printed values unreadable (000266) | multi-series line charts never print values | multi-series line charts |
| F12 | the automated overlap check (15 %) missed 000266 | threshold 5 %, rotated labels compared in their rotated frame | QC script |

A new automated check (QA answers recomputed from gold) was added at the same time.
After the fixes the pipeline was re-run from the seed; all 300 originals pass every automated check
and all 60 reviewed IDs pass all five criteria in pass 2.

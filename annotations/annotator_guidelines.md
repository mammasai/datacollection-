# Annotator and reviewer guidelines — DZ-I2S

## A. What is ground truth here
The structured content (`annotations.structured`) is the gold: it is the data the image was drawn
from. Reviewers do **not** re-label values; they check that the **image faithfully shows the gold**
and that the gold is unambiguous from the image alone.

## B. Conventions
- **Text order**: `text` is stored in logical (typing) order. Arabic is never stored reversed.
- **Bilingual labels** `AR / FR` are drawn as two lines; each line is a separate `ocr_lines` entry
  (`part` 0 = Arabic, 1 = French) with the same `ref`.
- **Boxes**: `[x, y, w, h]` in pixels, origin top-left. `quad` = 4 corners clockwise from the
  visual top-left of the text; it differs from `bbox` only for rotated labels.
- **Numbers**: `value` is the exact number; `value_labels`/`text` is the exact printed string
  (French `1 234,5`; Arabic `1,234.5` or `١٬٢٣٤٫٥`).
- **Charts**: category order in `categories` is logical order (first item = first category of the
  data table). In RTL charts the first category is drawn at the **right**.
  `values_printed = false` means the values must be read from the axis.
- **Tables**: `row`/`col` count header rows; `rowspan`/`colspan` follow HTML semantics.
- **Forms**: one field = key + value; `value_normalized` is ISO date / number / Latin name.
  Checkbox state is `checked` (✓ drawn) or not.
- **Diagrams**: `edges` are directed; flowchart decision edges carry the label Oui/Non (نعم/لا).

## C. Review procedure (20 % audit, two reviewers, independently)
1. Open `quality/reviewed_sample_ids.csv`. R1 = first student, R2 = second student. Do not look at
   the other reviewer's columns until both have finished.
2. For each ID run `python scripts/show_sample.py <ID>`; look at the overlay PNG and the gold JSON.
3. Put 1 or 0 for each criterion:
   - `rendering_ok` — no broken/disconnected Arabic letters, no reversed words, nothing cut off.
   - `text_legible` — every line can be read by a person at 100 % zoom.
   - `values_match` — every printed or plotted value agrees with the gold (allow axis-reading
     precision only when `values_printed = false`; then check the bar/point height against the ticks).
   - `structure_ok` — rows/columns/spans, fields, series, nodes and edges match the image.
   - `qa_correct` — both answers are correct and answerable from the image only.
4. Any 0 → explain in `notes` (what, where). Overlapping value labels are not an error by themselves
   (they are flagged hard cases) unless a value becomes impossible to read.
5. After both finish, run `python scripts/compute_agreement.py`, discuss each disagreement, write the
   decision in `resolution` and the resolver code (R1/R2/BOTH) in `resolved_by`. Fix the generator or
   renderer if a real error is found, re-run `run_all.sh`, and record the change in the dataset card.

## D. Photographing (see collection_protocol.md §5)
Whole page visible; no people, screens or personal items; follow the planned condition; log each photo.

#!/usr/bin/env python3
"""Draw the documented random 20 % audit subset (stratified by subtype, seed 2026) and write
quality/reviewed_sample_ids.csv with empty columns for TWO independent reviewers (R1, R2).

Each reviewer opens the image and the gold JSON (scripts/show_sample.py ID) and answers,
WITHOUT seeing the other reviewer's sheet:
  rendering_ok       1 = image renders correctly (no broken glyphs, reversed Arabic, missing parts)
  text_legible       1 = every annotated text line is readable by a person
  values_match       1 = every printed/plotted value agrees with the gold JSON
  structure_ok       1 = rows/columns, fields, series or graph edges in gold match the image
  qa_correct         1 = both QA answers are correct and answerable from the image alone
  notes              free text (describe any problem)
Usage: python scripts/make_review_sheet.py
"""
import csv
import json
import os
import random

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CRIT = ["rendering_ok", "text_legible", "values_match", "structure_ok", "qa_correct"]


def main():
    labels = [json.loads(l) for l in open(os.path.join(ROOT, "annotations/labels.jsonl"), encoding="utf-8")]
    rng = random.Random(2026)
    by = {}
    for r in labels:
        by.setdefault(r["subtype"], []).append(r["sample_id"])
    pick = []
    for sub in sorted(by):
        pick += rng.sample(sorted(by[sub]), max(1, round(0.2 * len(by[sub]))))
    pick.sort()
    p = os.path.join(ROOT, "quality/reviewed_sample_ids.csv")
    if os.path.exists(p):
        print("exists, not overwritten:", p); return
    with open(p, "w", newline="", encoding="utf-8") as h:
        w = csv.writer(h)
        w.writerow(["sample_id"] + [f"R1_{c}" for c in CRIT] + ["R1_notes"] + [f"R2_{c}" for c in CRIT] + ["R2_notes", "resolution", "resolved_by"])
        for s in pick:
            w.writerow([s] + [""] * (2 * len(CRIT) + 4))
    print(f"wrote {len(pick)} audit IDs to {p}")


if __name__ == "__main__":
    main()

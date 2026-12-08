#!/usr/bin/env python3
"""Register the printed-and-photographed subset (physical acquisition by the students).

Protocol (documentation/collection_protocol.md, section 5):
  1. print the IDs listed in metadata/capture_plan.csv on A4 paper,
  2. photograph each print with a phone under the planned condition,
  3. copy the photo to data/derived/captured/raw/<ID>_C1.jpg (raw/ is git-ignored),
  4. fill one row per photo in metadata/capture_log.csv,
  5. run this script: it strips ALL EXIF/GPS metadata, re-encodes to
     data/derived/captured/<ID>_C1.jpg and writes annotations/captured_labels.jsonl.

Gold values, text and structure transfer exactly from the parent (the paper shows the same
content). Pixel boxes do NOT transfer (perspective is unknown), so captured records carry
no boxes; optional corner points of the page can be added in capture_log.csv.

Usage: python scripts/register_captures.py
"""
import csv
import json
import os
import sys

from PIL import Image, ImageOps

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BOXKEYS = {"bbox", "quad", "field_bbox", "box_bbox", "key_bboxes", "value_bboxes"}
CONDITIONS = {"lighting": {"daylight", "indoor_lamp", "low_light", "mixed"},
              "angle": {"frontal", "oblique_15", "oblique_30"},
              "surface": {"flat", "curved", "handheld"}}


def strip_boxes(o):
    if isinstance(o, dict):
        return {k: strip_boxes(v) for k, v in o.items() if k not in BOXKEYS}
    if isinstance(o, list):
        return [strip_boxes(v) for v in o]
    return o


def main():
    log = os.path.join(ROOT, "metadata/capture_log.csv")
    if not os.path.exists(log):
        sys.exit("metadata/capture_log.csv not found")
    parents = {json.loads(l)["sample_id"]: json.loads(l) for l in open(os.path.join(ROOT, "annotations/labels.jsonl"), encoding="utf-8")}
    out, errs = [], []
    for row in csv.DictReader(open(log, encoding="utf-8")):
        cid, pid = row["capture_id"].strip(), row["parent_id"].strip()
        if not cid:
            continue
        if pid not in parents:
            errs.append(f"{cid}: unknown parent {pid}"); continue
        for k, allowed in CONDITIONS.items():
            if row[k] not in allowed:
                errs.append(f"{cid}: {k}={row[k]!r} not in {sorted(allowed)}")
        raw = os.path.join(ROOT, "data/derived/captured/raw", cid + ".jpg")
        if not os.path.exists(raw):
            errs.append(f"{cid}: missing {raw}"); continue
        im = ImageOps.exif_transpose(Image.open(raw)).convert("RGB")
        im.thumbnail((2000, 2000))
        dst = os.path.join(ROOT, "data/derived/captured", cid + ".jpg")
        im.save(dst, "JPEG", quality=90)  # saved without EXIF
        p = parents[pid]
        r = json.loads(json.dumps(p))
        r.update({"sample_id": cid, "parent_id": pid, "relative_path": f"data/derived/captured/{cid}.jpg",
                  "capture_context": "printed_and_photographed", "collected_on": row["capture_date"],
                  "image_size": list(im.size), "annotations": strip_boxes(p["annotations"]),
                  "capture": {k: row[k] for k in ("device_code", "lighting", "angle", "surface", "notes")},
                  "verified": False, "human_review": None,
                  "quality_flags": [f for f in row.get("quality_flags", "").split(";") if f]})
        out.append(r)
    if errs:
        print("\n".join(errs)); sys.exit(1)
    with open(os.path.join(ROOT, "annotations/captured_labels.jsonl"), "w", encoding="utf-8") as h:
        for r in out:
            h.write(json.dumps(r, ensure_ascii=False) + "\n")
    print("registered captures:", len(out))


if __name__ == "__main__":
    main()

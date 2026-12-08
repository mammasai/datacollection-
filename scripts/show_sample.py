#!/usr/bin/env python3
"""Reviewer helper: draw every annotated box on a sample and print its gold JSON.

Usage: python scripts/show_sample.py DZI2S_000015 [--out review_overlays/]
Writes <out>/<ID>_overlay.png (red = text lines, green = marks/cells/fields, blue = nodes)
"""
import argparse
import json
import os

from PIL import Image, ImageDraw

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("sample_id")
    ap.add_argument("--out", default="review_overlays")
    a = ap.parse_args()
    rec = None
    for fn in ("annotations/labels.jsonl", "annotations/derived_labels.jsonl", "annotations/simulated_capture_labels.jsonl"):
        for l in open(os.path.join(ROOT, fn), encoding="utf-8"):
            r = json.loads(l)
            if r["sample_id"] == a.sample_id:
                rec = r
    if rec is None:
        raise SystemExit("unknown id")
    im = Image.open(os.path.join(ROOT, rec["relative_path"])).convert("RGB")
    d = ImageDraw.Draw(im)
    A = rec["annotations"]
    for o in A["ocr_lines"]:
        d.polygon([tuple(p) for p in o["quad"]], outline=(220, 30, 30))
    for k in ("marks", "cells"):
        for x in A.get(k, []):
            if x.get("bbox"):
                bx, by, bw, bh = x["bbox"]; d.rectangle([bx, by, bx + bw, by + bh], outline=(20, 170, 60), width=2)
    for x in A.get("fields", []):
        if x.get("field_bbox"):
            bx, by, bw, bh = x["field_bbox"]; d.rectangle([bx, by, bx + bw, by + bh], outline=(20, 170, 60), width=2)
    for x in A.get("nodes", []):
        bx, by, bw, bh = x["bbox"]; d.rectangle([bx, by, bx + bw, by + bh], outline=(30, 80, 220), width=2)
    os.makedirs(os.path.join(ROOT, a.out), exist_ok=True)
    p = os.path.join(ROOT, a.out, a.sample_id + "_overlay.png")
    im.save(p)
    print(json.dumps({"structured": A["structured"], "questions": A["questions"]}, ensure_ascii=False, indent=1))
    print("overlay:", p)


if __name__ == "__main__":
    main()

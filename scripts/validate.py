#!/usr/bin/env python3
"""Validate the frozen dataset. Exits non-zero on any failure (no silent failures).

  * every record matches annotations/annotation_schema.json
  * sample IDs are unique; every image/source/html path resolves; image size matches the file
  * every box lies inside its image (1 px tolerance)
  * every QA evidence ref resolves to an annotated element
  * metadata/checksums.sha256 matches the files on disk  (create it with --write-checksums)
  * manifest rows == label records

Usage: python scripts/validate.py [--write-checksums]
"""
import argparse
import csv
import glob
import hashlib
import json
import os
import sys

from jsonschema import Draft202012Validator
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CHECKSUM_GLOBS = ["data/originals/images/*.png", "data/originals/sources/*.json", "data/originals/html/*.html",
                  "data/derived/degraded/*.jpg", "data/derived/captured/*.jpg", "data/derived/simulated_capture/*.jpg", "annotations/*.jsonl",
                  "annotations/annotation_schema.json", "metadata/manifest.csv"]


def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()


def boxes(obj):
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k in ("bbox", "field_bbox", "box_bbox") and isinstance(v, list) and len(v) == 4:
                yield v
            elif k in ("key_bboxes", "value_bboxes"):
                yield from v
            else:
                yield from boxes(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from boxes(v)


def refs_of(ann):
    s = set()
    for k in ("marks", "cells", "fields", "checkboxes", "nodes"):
        for x in ann.get(k, []):
            if x.get("ref"):
                s.add(x["ref"])
    for e in ann.get("edges", []):
        s.add(f"edge:{e['from']}->{e['to']}")
    return s


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--write-checksums", action="store_true")
    a = ap.parse_args()
    errors = []
    schema = json.load(open(os.path.join(ROOT, "annotations/annotation_schema.json")))
    V = Draft202012Validator(schema)
    recs = []
    for fn in ("annotations/labels.jsonl", "annotations/derived_labels.jsonl", "annotations/simulated_capture_labels.jsonl",
               "annotations/captured_labels.jsonl"):
        p = os.path.join(ROOT, fn)
        if os.path.exists(p):
            for i, l in enumerate(open(p, encoding="utf-8")):
                if l.strip():
                    recs.append((fn, i + 1, json.loads(l)))
    ids = set()
    for fn, ln, r in recs:
        where = f"{fn}:{ln} {r.get('sample_id')}"
        for e in V.iter_errors(r):
            errors.append(f"{where} schema: {e.message[:160]} at {list(e.path)[:6]}")
        if r["sample_id"] in ids:
            errors.append(f"{where} duplicate sample_id")
        ids.add(r["sample_id"])
        ip = os.path.join(ROOT, r["relative_path"])
        if not os.path.exists(ip):
            errors.append(f"{where} missing image"); continue
        for k in ("source_json", "render_html"):
            if r.get(k) and not os.path.exists(os.path.join(ROOT, r[k])):
                errors.append(f"{where} missing {k}")
        W, H = Image.open(ip).size
        if r["capture_context"] != "printed_and_photographed":
            if [W, H] != r["image_size"]:
                errors.append(f"{where} image_size {r['image_size']} != file {[W, H]}")
            if any("bbox" not in o or "quad" not in o for o in r["annotations"]["ocr_lines"]):
                errors.append(f"{where} ocr line without bbox/quad")
            for b in boxes(r["annotations"]):
                if b is None:
                    continue
                x, y, w, h = b
                if x < -1 or y < -1 or x + w > W + 1 or y + h > H + 1 or w < 0 or h < 0 or (w == 0 and h == 0):
                    errors.append(f"{where} box outside image or degenerate {b}"); break
        ann = r["annotations"]; refs = refs_of(ann)
        nrow_hdr = 2 if r["subtype"] == "hierarchical_table" else 1
        for q in ann["questions"]:
            for ev in q["evidence_refs"]:
                if ev.startswith("cell:") and r["family"] == "table":
                    i, j = map(int, ev.split(":")[1:])
                    ev = f"cell:{i + nrow_hdr}:{j + 1}"
                if ev not in refs:
                    errors.append(f"{where} unresolved evidence ref {ev}")
        if r.get("parent_id") and r["parent_id"] not in ids and not any(x[2]["sample_id"] == r["parent_id"] for x in recs):
            errors.append(f"{where} parent_id not found")
    man = list(csv.DictReader(open(os.path.join(ROOT, "metadata/manifest.csv"), encoding="utf-8")))
    n_orig = sum(1 for fn, _, _ in recs if fn == "annotations/labels.jsonl")
    if len(man) != n_orig:
        errors.append(f"manifest rows {len(man)} != labels {n_orig}")
    files = sorted(f for g in CHECKSUM_GLOBS for f in glob.glob(os.path.join(ROOT, g)))
    cpath = os.path.join(ROOT, "metadata/checksums.sha256")
    if a.write_checksums:
        with open(cpath, "w") as h:
            for f in files:
                h.write(f"{sha(f)}  {os.path.relpath(f, ROOT)}\n")
        print(f"wrote {len(files)} checksums")
    if not os.path.exists(cpath):
        errors.append("metadata/checksums.sha256 missing (run with --write-checksums)")
    else:
        listed = {}
        for l in open(cpath):
            hsh, p = l.rstrip("\n").split("  ", 1); listed[p] = hsh
        for f in files:
            rp = os.path.relpath(f, ROOT)
            if rp not in listed:
                errors.append(f"checksum missing for {rp}")
            elif listed[rp] != sha(f):
                errors.append(f"checksum mismatch for {rp}")
        for rp in listed:
            if not os.path.exists(os.path.join(ROOT, rp)):
                errors.append(f"checksum lists missing file {rp}")
    print(f"records: {len(recs)} (originals {n_orig}); files checksummed: {len(files)}")
    if errors:
        print(f"VALIDATION FAILED: {len(errors)} problem(s)")
        for e in errors[:50]:
            print("  -", e)
        sys.exit(1)
    print("VALIDATION PASSED")


if __name__ == "__main__":
    main()

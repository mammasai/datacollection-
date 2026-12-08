#!/usr/bin/env python3
"""Rendering-legibility audit with an independent OCR engine (Tesseract 5).

Each annotated text line is cropped from the PNG (axis-aligned box + 3 px), upscaled x2 and
read by Tesseract (ara for Arabic script, fra otherwise, --psm 7). We report character error
rate (CER) between OCR output and the gold string.

IMPORTANT: this is NOT a ground-truth check (the gold strings are known by construction). It
estimates whether printed text is legible and un-clipped; high CER lines are flagged for the
human review. Rotated labels are skipped because the crop is not deskewed.

Usage: python scripts/ocr_audit.py [--subset quality/reviewed_sample_ids.csv] [--workers 2]
"""
import argparse
import csv
import json
import os
import re
import subprocess
import unicodedata
from multiprocessing import Pool

from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AR = re.compile(r"[؀-ۿ]")


def norm(t):
    t = unicodedata.normalize("NFKC", t)
    t = t.translate(str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789"))
    t = re.sub(r"[ً-ْـ]", "", t)  # harakat, tatweel
    t = t.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا").replace("ى", "ي").replace("ة", "ه")
    return re.sub(r"\s+", "", t)


def lev(a, b):
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1]


def job(args):
    sid, path, lines = args
    im = Image.open(os.path.join(ROOT, path)).convert("L")
    W, H = im.size
    out = []
    for ln in lines:
        x, y, w, h = ln["bbox"]
        crop = im.crop((max(0, int(x) - 3), max(0, int(y) - 3), min(W, int(x + w) + 4), min(H, int(y + h) + 4)))
        crop = crop.resize((crop.width * 2, crop.height * 2), Image.LANCZOS)
        lang = "ara" if AR.search(ln["text"]) else "fra"
        tmp = f"/tmp/ocr_{os.getpid()}.png"
        crop.save(tmp)
        try:
            txt = subprocess.run(["tesseract", tmp, "stdout", "-l", lang, "--psm", "7"], capture_output=True, text=True, timeout=30).stdout.strip()
        except Exception:
            txt = ""
        g, o = norm(ln["text"]), norm(txt)
        cer = lev(g, o) / max(1, len(g))
        out.append({"sample_id": sid, "line_id": ln["line_id"], "role": ln["role"], "script": ln["script"], "lang": lang,
                    "gold": ln["text"], "ocr": txt, "cer": round(cer, 4)})
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--subset")
    ap.add_argument("--workers", type=int, default=2)
    a = ap.parse_args()
    labels = [json.loads(l) for l in open(os.path.join(ROOT, "annotations/labels.jsonl"), encoding="utf-8")]
    if a.subset:
        keep = {r["sample_id"] for r in csv.DictReader(open(a.subset, encoding="utf-8"))}
        labels = [r for r in labels if r["sample_id"] in keep]
    jobs = []
    for r in labels:
        rot = r["render_info"].get("rotated_x_labels")
        lines = [l for l in r["annotations"]["ocr_lines"]
                 if l["role"] not in ("watermark",) and not (rot and l["role"] == "category_label") and len(norm(l["text"])) >= 1]
        jobs.append((r["sample_id"], r["relative_path"], lines))
    rows = []
    with Pool(a.workers) as p:
        for res in p.imap_unordered(job, jobs, chunksize=2):
            rows += res
    rows.sort(key=lambda x: (x["sample_id"], x["line_id"]))
    with open(os.path.join(ROOT, "quality/ocr_audit_lines.csv"), "w", newline="", encoding="utf-8") as h:
        w = csv.DictWriter(h, fieldnames=list(rows[0].keys()))
        w.writeheader(); w.writerows(rows)
    summ = {}
    for key in ("lang", "role", "script"):
        g = {}
        for r in rows:
            g.setdefault(r[key], []).append(r["cer"])
        summ[key] = {k: {"n": len(v), "mean_cer": round(sum(v) / len(v), 4),
                         "exact_match_rate": round(sum(1 for c in v if c == 0) / len(v), 4)} for k, v in sorted(g.items())}
    allc = [r["cer"] for r in rows]
    summ["overall"] = {"n_lines": len(rows), "n_samples": len(jobs), "mean_cer": round(sum(allc) / len(allc), 4),
                       "exact_match_rate": round(sum(1 for c in allc if c == 0) / len(allc), 4),
                       "lines_cer_gt_0.5": sum(1 for c in allc if c > 0.5)}
    json.dump(summ, open(os.path.join(ROOT, "quality/ocr_audit_summary.json"), "w"), indent=1)
    print(json.dumps(summ["overall"], indent=1)); print(json.dumps(summ["lang"], indent=1))


if __name__ == "__main__":
    main()

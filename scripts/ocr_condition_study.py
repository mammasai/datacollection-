#!/usr/bin/env python3
"""Same text, different acquisition: Tesseract CER on paired versions of the same samples.

For every parent in the simulated-capture plan (60 IDs), each annotated line is read in
  clean      : the original PNG
  degraded   : the scan-like derivative (if the parent is in the degraded subset)
  simulated  : the simulated phone capture
Crops are rectified from the line's 4-point quad with a perspective warp, so geometry is
identical across conditions and only acquisition changes. Rotated category labels are
skipped. Output: quality/ocr_condition_study.json and quality/ocr_condition_lines.csv.

Usage: python scripts/ocr_condition_study.py --workers 2
"""
import argparse
import csv
import json
import os
import subprocess
import sys
from multiprocessing import Pool

import cv2
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
from ocr_audit import AR, lev, norm  # noqa: E402


def rectify(img, quad, pad=3):
    q = np.array(quad, np.float32)
    w = max(np.linalg.norm(q[1] - q[0]), np.linalg.norm(q[2] - q[3]))
    h = max(np.linalg.norm(q[3] - q[0]), np.linalg.norm(q[2] - q[1]))
    W, H = int(round(w + 2 * pad)), int(round(h + 2 * pad))
    dst = np.array([[pad, pad], [pad + w, pad], [pad + w, pad + h], [pad, pad + h]], np.float32)
    M = cv2.getPerspectiveTransform(q, dst)
    crop = cv2.warpPerspective(img, M, (max(W, 4), max(H, 4)), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
    return cv2.resize(crop, None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC)


def job(args):
    cond, sid, parent, path, lines = args
    img = cv2.imread(os.path.join(ROOT, path), cv2.IMREAD_GRAYSCALE)
    out = []
    tmp = f"/tmp/ocrc_{os.getpid()}.png"
    for ln in lines:
        cv2.imwrite(tmp, rectify(img, ln["quad"]))
        lang = "ara" if AR.search(ln["text"]) else "fra"
        try:
            txt = subprocess.run(["tesseract", tmp, "stdout", "-l", lang, "--psm", "7"], capture_output=True, text=True, timeout=30).stdout.strip()
        except Exception:
            txt = ""
        g = norm(ln["text"])
        out.append({"condition": cond, "parent_id": parent, "sample_id": sid, "line_id": ln["line_id"], "lang": lang,
                    "script": ln["script"], "gold": ln["text"], "ocr": txt, "cer": round(lev(g, norm(txt)) / max(1, len(g)), 4)})
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=2)
    ap.add_argument("--from-csv", action="store_true", help="recompute the summary from quality/ocr_condition_lines.csv")
    a = ap.parse_args()
    load = lambda f: [json.loads(l) for l in open(os.path.join(ROOT, f), encoding="utf-8")]
    orig = {r["sample_id"]: r for r in load("annotations/labels.jsonl")}
    sim = load("annotations/simulated_capture_labels.jsonl")
    deg = {r["parent_id"]: r for r in load("annotations/derived_labels.jsonl")}
    parents = [s["parent_id"] for s in sim]
    jobs = []

    def lines_of(r):
        rot = r["render_info"].get("rotated_x_labels")
        return [l for l in r["annotations"]["ocr_lines"] if l["role"] != "watermark" and not (rot and l["role"] == "category_label") and norm(l["text"])]
    for s in sim:
        p = s["parent_id"]
        jobs.append(("clean", p, p, orig[p]["relative_path"], lines_of(orig[p])))
        jobs.append(("simulated_capture:" + s["capture"]["lighting"] + "/" + s["capture"]["surface"], s["sample_id"], p, s["relative_path"], lines_of(s)))
        if p in deg:
            jobs.append(("degraded", deg[p]["sample_id"], p, deg[p]["relative_path"], lines_of(deg[p])))
    rows = []
    if a.from_csv:
        rows = list(csv.DictReader(open(os.path.join(ROOT, "quality/ocr_condition_lines.csv"), encoding="utf-8")))
        for r in rows:
            r["cer"] = float(r["cer"])
    else:
        with Pool(a.workers) as pool:
            for res in pool.imap_unordered(job, jobs, chunksize=1):
                rows += res
        rows.sort(key=lambda r: (r["parent_id"], r["condition"], r["line_id"]))
        with open(os.path.join(ROOT, "quality/ocr_condition_lines.csv"), "w", newline="", encoding="utf-8") as h:
            w = csv.DictWriter(h, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)

    def summ(rs):
        c = [r["cer"] for r in rs]
        return {"n_lines": len(c), "mean_cer": round(sum(c) / len(c), 4), "exact_match_rate": round(sum(1 for x in c if x == 0) / len(c), 4)} if c else None
    res = {"n_parents": len(parents), "by_condition": {}, "by_condition_and_model": {}}
    conds = sorted({r["condition"] for r in rows})
    for c in conds + ["simulated_capture (all)"]:
        sel = [r for r in rows if (r["condition"] == c) or (c == "simulated_capture (all)" and r["condition"].startswith("simulated_capture:"))]
        res["by_condition"][c] = summ(sel)
        res["by_condition_and_model"][c] = {m: summ([r for r in sel if r["lang"] == m]) for m in ("ara", "fra")}
        if c != "clean":  # clean baseline on exactly the same parents (paired comparison)
            ps = {r["parent_id"] for r in sel}
            res["by_condition"][c]["clean_same_parents_cer"] = summ([r for r in rows if r["condition"] == "clean" and r["parent_id"] in ps])["mean_cer"]
            res["by_condition"][c]["clean_same_parents_exact"] = summ([r for r in rows if r["condition"] == "clean" and r["parent_id"] in ps])["exact_match_rate"]
    # paired comparison on the parents that have all three versions
    trip = sorted(set(deg) & set(parents))
    pc = {}
    for c in ("clean", "degraded", "simulated"):
        sel = [r for r in rows if r["parent_id"] in trip and (r["condition"] == c or (c == "simulated" and r["condition"].startswith("simulated_capture:")))]
        pc[c] = summ(sel)
    res["paired_three_versions"] = {"n_parents": len(trip), **pc}
    json.dump(res, open(os.path.join(ROOT, "quality/ocr_condition_study.json"), "w"), indent=1)
    print(json.dumps(res["by_condition"], indent=1)); print(json.dumps(res["paired_three_versions"], indent=1))


if __name__ == "__main__":
    main()

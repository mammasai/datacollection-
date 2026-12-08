#!/usr/bin/env python3
"""Create the 'degraded' derived subset: scan/phone-like degradations of 20% of the originals.

Each derived image keeps a link to its parent sample, the exact transform parameters,
and all boxes re-projected through the same affine transform (axis-aligned envelope of the
rotated box). Derived samples inherit the parent's split to avoid leakage.

Usage: python scripts/make_derived.py --fraction 0.2 --seed 2026
"""
import argparse
import io
import json
import math
import os
import random

import numpy as np
from PIL import Image, ImageFilter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def transform_box(b, M, W2, H2):
    x, y, w, h = b
    pts = np.array([[x, y, 1], [x + w, y, 1], [x, y + h, 1], [x + w, y + h, 1]]).T
    q = M @ pts
    x0, y0 = max(0.0, q[0].min()), max(0.0, q[1].min())
    x1, y1 = min(W2, q[0].max()), min(H2, q[1].max())
    return [round(x0, 1), round(y0, 1), round(max(0, x1 - x0), 1), round(max(0, y1 - y0), 1)]


def walk_boxes(obj, fn, qfn=None):
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k in ("bbox", "field_bbox", "box_bbox") and isinstance(v, list) and len(v) == 4 and all(isinstance(t, (int, float)) for t in v):
                obj[k] = fn(v)
            elif k == "quad" and qfn is not None:
                obj[k] = qfn(v)
            elif k in ("key_bboxes", "value_bboxes"):
                obj[k] = [fn(t) for t in v]
            else:
                walk_boxes(v, fn, qfn)
    elif isinstance(obj, list):
        for v in obj:
            walk_boxes(v, fn, qfn)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--fraction", type=float, default=0.2)
    ap.add_argument("--seed", type=int, default=2026)
    a = ap.parse_args()
    rng = random.Random(a.seed + 99)
    labels = [json.loads(l) for l in open(os.path.join(ROOT, "annotations/labels.jsonl"), encoding="utf-8")]
    by_sub = {}
    for r in labels:
        by_sub.setdefault(r["subtype"], []).append(r)
    chosen = []
    for sub in sorted(by_sub):
        g = by_sub[sub]
        chosen += rng.sample(g, max(1, round(len(g) * a.fraction)))
    out_dir = os.path.join(ROOT, "data/derived/degraded")
    os.makedirs(out_dir, exist_ok=True)
    out = []
    for r in sorted(chosen, key=lambda x: x["sample_id"]):
        im = Image.open(os.path.join(ROOT, r["relative_path"])).convert("RGB")
        W, H = im.size
        p = {"rotation_deg": round(rng.uniform(-2.5, 2.5), 2), "scale": round(rng.uniform(0.72, 0.92), 3),
             "blur_radius": round(rng.uniform(0.3, 1.1), 2), "noise_sigma": round(rng.uniform(2, 7), 1),
             "jpeg_quality": rng.randint(35, 65), "brightness": round(rng.uniform(0.88, 1.06), 3)}
        s = p["scale"]; th = math.radians(p["rotation_deg"])
        im2 = im.resize((round(W * s), round(H * s)), Image.BICUBIC)
        rot = im2.rotate(p["rotation_deg"], resample=Image.BICUBIC, expand=True, fillcolor=(236, 234, 228))
        W2, H2 = rot.size
        # forward affine: scale, then rotate about the centre of the scaled image (PIL rotates counter-clockwise)
        cx, cy = W * s / 2, H * s / 2
        c, sn = math.cos(th), math.sin(th)
        R = np.array([[c, sn, 0], [-sn, c, 0], [0, 0, 1]])
        T1 = np.array([[1, 0, -cx], [0, 1, -cy], [0, 0, 1]])
        T2 = np.array([[1, 0, W2 / 2], [0, 1, H2 / 2], [0, 0, 1]])
        S = np.diag([s, s, 1])
        M = (T2 @ R @ T1 @ S)[:2]
        rot = rot.filter(ImageFilter.GaussianBlur(p["blur_radius"]))
        arr = np.asarray(rot).astype(np.float32) * p["brightness"]
        nrng = np.random.default_rng(int(r["sample_id"][-6:]) + a.seed)
        arr = np.clip(arr + nrng.normal(0, p["noise_sigma"], arr.shape), 0, 255).astype(np.uint8)
        did = r["sample_id"] + "_D1"
        buf = io.BytesIO(); Image.fromarray(arr).save(buf, "JPEG", quality=p["jpeg_quality"])
        open(os.path.join(out_dir, did + ".jpg"), "wb").write(buf.getvalue())
        d = json.loads(json.dumps(r))
        walk_boxes(d["annotations"], lambda b: transform_box(b, M, W2, H2),
                   lambda q: [[round(float(v), 1) for v in (M @ np.array([x, y, 1.0]))] for x, y in q])
        d.update({"sample_id": did, "parent_id": r["sample_id"], "relative_path": f"data/derived/degraded/{did}.jpg",
                  "capture_context": "synthetic_degradation", "image_size": [W2, H2],
                  "derivation": {"type": "degradation", "params": p, "affine_2x3": [[round(v, 6) for v in row] for row in M.tolist()],
                                 "box_rule": "axis-aligned envelope of the transformed box, clipped to the image"},
                  "verified": False, "quality_flags": []})
        out.append(d)
    with open(os.path.join(ROOT, "annotations/derived_labels.jsonl"), "w", encoding="utf-8") as h:
        for d in out:
            h.write(json.dumps(d, ensure_ascii=False) + "\n")
    print("derived:", len(out))


if __name__ == "__main__":
    main()

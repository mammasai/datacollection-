#!/usr/bin/env python3
"""Simulated phone captures of printed pages (NOT real photographs).

For each ID in metadata/capture_plan.csv the clean image is laid on white paper, placed on a
synthetic table, warped by a perspective transform (angle condition), optionally bent
(curved / handheld surface), lit (lighting condition: colour cast, vignette, shadow band,
glare) and degraded like a phone photo (blur, sensor noise, JPEG).

The forward geometric mapping is known exactly, so every quad is projected point by point
and every bbox is the envelope of its projected outline (corners + edge mid-points).
Records go to annotations/simulated_capture_labels.jsonl with
capture_context = "simulated_capture". Real photographs, if any, are registered separately
by scripts/register_captures.py.

Usage: python scripts/make_simulated_captures.py --seed 2026
"""
import argparse
import csv
import json
import os
import random

import cv2
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KEYSTONE = {"frontal": 0.015, "oblique_15": 0.07, "oblique_30": 0.14}


def make_table(h, w, rng):
    base = np.array(rng.choice([(122, 92, 64), (150, 120, 90), (95, 85, 78), (180, 170, 155), (60, 62, 70)]), np.float32)
    y = np.linspace(0, 1, h)[:, None]
    x = np.linspace(0, 1, w)[None, :]
    grain = np.sin((x * rng.uniform(30, 80) + np.sin(y * rng.uniform(3, 9)) * 2.0) * np.pi)  # wood-like streaks
    tex = base[None, None, :] * (0.92 + 0.06 * grain[..., None] + 0.05 * (y[..., None] - 0.5))
    nrng = np.random.default_rng(rng.randint(0, 2**31))
    tex += nrng.normal(0, 4, tex.shape)
    return np.clip(tex, 0, 255)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=2026)
    a = ap.parse_args()
    labels = {json.loads(l)["sample_id"]: json.loads(l) for l in open(os.path.join(ROOT, "annotations/labels.jsonl"), encoding="utf-8")}
    plan = list(csv.DictReader(open(os.path.join(ROOT, "metadata/capture_plan.csv"), encoding="utf-8")))
    out_dir = os.path.join(ROOT, "data/derived/simulated_capture"); os.makedirs(out_dir, exist_ok=True)
    out = []
    for row in plan:
        pid = row["parent_id"]; sid = pid + "_S1"
        rng = random.Random(f"{a.seed}:{sid}")
        rec = labels[pid]
        img = cv2.cvtColor(cv2.imread(os.path.join(ROOT, rec["relative_path"])), cv2.COLOR_BGR2RGB).astype(np.float32)
        h, w = img.shape[:2]
        # 1. paper: white margin around the printed content
        m = int(0.05 * max(w, h))
        paper = np.full((h + 2 * m, w + 2 * m, 3), 250.0, np.float32)
        paper[m:m + h, m:m + w] = img
        ph, pw = paper.shape[:2]
        # 2. output canvas and page placement with perspective
        W2, H2 = int(pw * 1.30), int(ph * 1.30)
        ks = KEYSTONE[row["planned_angle"]] * pw
        cx, cy = W2 / 2 + rng.uniform(-0.04, 0.04) * W2, H2 / 2 + rng.uniform(-0.04, 0.04) * H2
        sc = rng.uniform(0.80, 0.90)
        hw, hh = pw * sc / 2, ph * sc / 2
        top_narrow = rng.choice([True, False])
        dst = np.array([[-hw + (ks if top_narrow else 0), -hh], [hw - (ks if top_narrow else 0), -hh],
                        [hw - (0 if top_narrow else ks), hh], [-hw + (0 if top_narrow else ks), hh]], np.float32)
        th = np.deg2rad(rng.uniform(-4, 4))
        R = np.array([[np.cos(th), -np.sin(th)], [np.sin(th), np.cos(th)]], np.float32)
        dst = dst @ R.T + np.array([cx, cy], np.float32)
        dst += np.array([[rng.uniform(-0.01, 0.01) * pw, rng.uniform(-0.01, 0.01) * ph] for _ in range(4)], np.float32)
        src = np.array([[0, 0], [pw, 0], [pw, ph], [0, ph]], np.float32)
        Hm = cv2.getPerspectiveTransform(src, dst)
        bend = {"flat": 0.0, "curved": 0.022, "handheld": 0.010}[row["planned_surface"]] * H2
        # forward map (page px -> output px): homography, then vertical bend that depends on output x
        def fwd(pts):
            p = cv2.perspectiveTransform(np.asarray(pts, np.float32).reshape(-1, 1, 2), Hm).reshape(-1, 2)
            p[:, 1] += bend * np.sin(np.pi * np.clip(p[:, 0] / W2, 0, 1))
            return p
        # inverse sampling: undo bend, then inverse homography
        uu, vv = np.meshgrid(np.arange(W2, dtype=np.float32), np.arange(H2, dtype=np.float32))
        vv0 = vv - bend * np.sin(np.pi * uu / W2)
        Hi = np.linalg.inv(Hm)
        den = Hi[2, 0] * uu + Hi[2, 1] * vv0 + Hi[2, 2]
        mapx = ((Hi[0, 0] * uu + Hi[0, 1] * vv0 + Hi[0, 2]) / den).astype(np.float32)
        mapy = ((Hi[1, 0] * uu + Hi[1, 1] * vv0 + Hi[1, 2]) / den).astype(np.float32)
        page_w = cv2.remap(paper, mapx, mapy, cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=(-1, -1, -1))
        mask = (page_w[..., 0] >= 0).astype(np.float32)
        mask = cv2.GaussianBlur(mask, (3, 3), 0)[..., None]
        table = make_table(H2, W2, rng)
        # soft drop shadow of the page on the table
        sh = cv2.GaussianBlur(np.roll(np.roll(mask[..., 0], 8, 0), 6, 1), (31, 31), 0)[..., None]
        table = table * (1 - 0.35 * sh)
        comp = page_w.clip(0, 255) * mask + table * (1 - mask)
        # 3. lighting
        light = row["planned_lighting"]
        y = np.linspace(0, 1, H2)[:, None, None]; x = np.linspace(0, 1, W2)[None, :, None]
        vign = 1 - 0.35 * (((x - 0.5) ** 2 + (y - 0.5) ** 2) / 0.5)
        if light == "daylight":
            comp = comp * np.array([1.00, 1.00, 1.03]) * (0.97 + 0.06 * x)
        elif light == "indoor_lamp":
            comp = comp * np.array([1.06, 0.98, 0.82]) * vign
        elif light == "low_light":
            comp = comp * 0.58 * vign
        else:  # mixed: warm left, cool right, plus a shadow band
            comp = comp * (np.array([1.05, 0.98, 0.88]) * (1 - x) + np.array([0.92, 0.98, 1.06]) * x)
        if row["planned_surface"] == "handheld" or light == "mixed":
            x0 = rng.uniform(0.2, 0.7)
            band = np.exp(-((x - x0) ** 2) / (2 * 0.06 ** 2))
            comp = comp * (1 - 0.30 * band)  # hand / phone shadow
        if light in ("daylight", "mixed"):
            gx, gy = rng.uniform(0.25, 0.75), rng.uniform(0.25, 0.75)
            glare = np.exp(-(((x - gx) / 0.10) ** 2 + ((y - gy) / 0.07) ** 2))
            comp = comp + 70 * glare * mask
        # 4. camera: blur, noise, JPEG
        k = {"flat": 0.9, "curved": 1.0, "handheld": 1.2}[row["planned_surface"]]
        comp = cv2.GaussianBlur(comp.astype(np.float32), (0, 0), k * rng.uniform(0.5, 0.9))
        if row["planned_surface"] == "handheld":
            L = rng.randint(2, 4); ker = np.zeros((L, L), np.float32); ker[L // 2, :] = 1 / L
            comp = cv2.filter2D(comp, -1, ker)
        sigma = {"low_light": 9.0}.get(light, 3.5)
        nrng = np.random.default_rng(rng.randint(0, 2**31))
        comp = np.clip(comp + nrng.normal(0, sigma, comp.shape), 0, 255).astype(np.uint8)
        q = rng.randint(78, 92)
        cv2.imwrite(os.path.join(out_dir, sid + ".jpg"), cv2.cvtColor(comp, cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, q])

        # 5. annotations: project every quad / box through the same forward mapping
        def proj_box(b):
            x, y, bw, bh = b
            pts = [(x + t * bw, y) for t in (0, .5, 1)] + [(x + bw, y + bh * .5)] + [(x + t * bw, y + bh) for t in (1, .5, 0)] + [(x, y + bh * .5)]
            p = fwd([(px + m, py + m) for px, py in pts])
            x0, y0 = max(0.0, float(p[:, 0].min())), max(0.0, float(p[:, 1].min()))
            x1, y1 = min(float(W2), float(p[:, 0].max())), min(float(H2), float(p[:, 1].max()))
            return [round(x0, 1), round(y0, 1), round(max(0, x1 - x0), 1), round(max(0, y1 - y0), 1)]

        def proj_quad(qd):
            return [[round(float(u), 1), round(float(v), 1)] for u, v in fwd([(px + m, py + m) for px, py in qd])]

        def walk(o):
            if isinstance(o, dict):
                for kk, v in list(o.items()):
                    if kk in ("bbox", "field_bbox", "box_bbox") and isinstance(v, list) and len(v) == 4 and all(isinstance(t, (int, float)) for t in v):
                        o[kk] = proj_box(v)
                    elif kk == "quad":
                        o[kk] = proj_quad(v)
                    elif kk in ("key_bboxes", "value_bboxes"):
                        o[kk] = [proj_box(t) for t in v]
                    else:
                        walk(v)
            elif isinstance(o, list):
                for v in o:
                    walk(v)
        d = json.loads(json.dumps(rec))
        walk(d["annotations"])
        page_quad = [[round(float(u), 1), round(float(v), 1)] for u, v in fwd([(m, m), (m + w, m), (m + w, m + h), (m, m + h)])]
        d.update({"sample_id": sid, "parent_id": pid, "relative_path": f"data/derived/simulated_capture/{sid}.jpg",
                  "capture_context": "simulated_capture", "image_size": [W2, H2],
                  "capture": {"lighting": row["planned_lighting"], "angle": row["planned_angle"], "surface": row["planned_surface"],
                              "simulated": True, "jpeg_quality": q, "content_quad": page_quad,
                              "homography_page_to_image": [[round(float(v), 8) for v in r_] for r_ in Hm.tolist()],
                              "page_margin_px": m, "bend_amplitude_px": round(float(bend), 2),
                              "note": "Synthetic simulation of a phone photograph of a print. Not a real photograph."},
                  "verified": rec["verified"], "human_review": None, "quality_flags": list(rec["quality_flags"])})
        out.append(d)
    with open(os.path.join(ROOT, "annotations/simulated_capture_labels.jsonl"), "w", encoding="utf-8") as h:
        for d in out:
            h.write(json.dumps(d, ensure_ascii=False) + "\n")
    print("simulated captures:", len(out))


if __name__ == "__main__":
    main()

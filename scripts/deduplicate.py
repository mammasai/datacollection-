#!/usr/bin/env python3
"""Find duplicates at three levels and write quality/duplicates.json.

  exact   : identical image bytes (SHA-256)
  visual  : near-identical images (64-bit difference hash, Hamming distance <= 3, same size class)
  content : identical structured content (hash of the gold `content` object)

IDs are never renumbered: a duplicate is reported and, if removed, its ID is retired.
Usage: python scripts/deduplicate.py
"""
import hashlib
import json
import os
from itertools import combinations

import numpy as np
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def dhash(path, n=8):
    im = Image.open(path).convert("L").resize((n + 1, n), Image.LANCZOS)
    a = np.asarray(im, dtype=np.int16)
    bits = (a[:, 1:] > a[:, :-1]).flatten()
    return int("".join("1" if b else "0" for b in bits), 2)


def main():
    labels = [json.loads(l) for l in open(os.path.join(ROOT, "annotations/labels.jsonl"), encoding="utf-8")]
    exact, content, hashes = {}, {}, {}
    for r in labels:
        p = os.path.join(ROOT, r["relative_path"])
        exact.setdefault(hashlib.sha256(open(p, "rb").read()).hexdigest(), []).append(r["sample_id"])
        content.setdefault(hashlib.sha256(json.dumps(r["annotations"]["structured"], sort_keys=True, ensure_ascii=False).encode()).hexdigest(), []).append(r["sample_id"])
        hashes[r["sample_id"]] = (dhash(p), r["subtype"])
    near = []
    for (a, (ha, sa)), (b, (hb, sb)) in combinations(hashes.items(), 2):
        if sa == sb and bin(ha ^ hb).count("1") <= 3:
            near.append([a, b, bin(ha ^ hb).count("1")])
    out = {"n_samples": len(labels),
           "exact_duplicate_groups": [v for v in exact.values() if len(v) > 1],
           "content_duplicate_groups": [v for v in content.values() if len(v) > 1],
           "visual_near_duplicate_pairs": near,
           "note": "visual near-duplicates of different content are expected for templated layouts and are reviewed, not removed"}
    json.dump(out, open(os.path.join(ROOT, "quality/duplicates.json"), "w"), indent=1)
    print(f"exact groups: {len(out['exact_duplicate_groups'])}, content groups: {len(out['content_duplicate_groups'])}, "
          f"visual near pairs: {len(near)}")


if __name__ == "__main__":
    main()

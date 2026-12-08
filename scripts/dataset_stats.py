#!/usr/bin/env python3
"""Compute dataset statistics from the submitted files and draw the report figures.

Writes quality/dataset_stats.json, metadata/acquisition_summary.csv,
report/figures/{subtype_counts,script_counts,gallery}.png
Usage: python scripts/dataset_stats.py
"""
import collections
import csv
import json
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from PIL import Image  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
INK, MUTED, BAR = "#1f2937", "#6b7280", "#2a6fb0"


def load(fn):
    p = os.path.join(ROOT, fn)
    return [json.loads(l) for l in open(p, encoding="utf-8")] if os.path.exists(p) else []


def hbar(counter, title, path, order=None):
    items = [(k, counter[k]) for k in order] if order else counter.most_common()
    items = items[::-1]
    fig, ax = plt.subplots(figsize=(6.4, 0.32 * len(items) + 0.9), dpi=200)
    ax.barh([k for k, _ in items], [v for _, v in items], color=BAR, height=0.62)
    for i, (_, v) in enumerate(items):
        ax.text(v + max(c for _, c in items) * 0.01, i, str(v), va="center", fontsize=8, color=INK)
    ax.set_title(title, fontsize=10, color=INK, loc="left")
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    ax.spines["left"].set_color(MUTED); ax.spines["bottom"].set_color(MUTED)
    ax.tick_params(colors=INK, labelsize=8)
    ax.grid(axis="x", color="#e5e7eb", linewidth=0.6); ax.set_axisbelow(True)
    fig.tight_layout(); fig.savefig(path); plt.close(fig)


def main():
    L = load("annotations/labels.jsonl"); D = load("annotations/derived_labels.jsonl"); C = load("annotations/captured_labels.jsonl"); S = load("annotations/simulated_capture_labels.jsonl")
    st = {"originals": len(L), "derived_degraded": len(D), "simulated_capture": len(S), "captured": len(C)}
    st["usable_originals"] = sum(1 for r in L if r["verified"])
    st["by_family"] = dict(collections.Counter(r["family"] for r in L))
    st["by_subtype"] = dict(collections.Counter(r["subtype"] for r in L))
    st["by_language"] = dict(collections.Counter(r["language"] for r in L))
    st["by_direction"] = dict(collections.Counter(r["direction"] for r in L))
    st["by_digit_style"] = dict(collections.Counter(r["digit_style"] for r in L))
    st["by_split"] = dict(collections.Counter(r["split"] for r in L))
    st["by_theme"] = dict(collections.Counter(r["style"]["theme"] for r in L))
    lang_sub = collections.defaultdict(dict)
    for r in L:
        lang_sub[r["subtype"]][r["language"]] = lang_sub[r["subtype"]].get(r["language"], 0) + 1
    st["subtype_x_language"] = lang_sub
    ocr = [o for r in L for o in r["annotations"]["ocr_lines"]]
    st["ocr_lines"] = len(ocr)
    st["ocr_by_script"] = dict(collections.Counter(o["script"] for o in ocr))
    st["ocr_by_role"] = dict(collections.Counter(o["role"] for o in ocr))
    st["chars_total"] = sum(len(o["text"]) for o in ocr)
    st["marks"] = sum(len(r["annotations"].get("marks", [])) for r in L)
    st["table_cells"] = sum(len(r["annotations"].get("cells", [])) for r in L if r["family"] == "table")
    st["invoice_item_cells"] = sum(len(r["annotations"].get("cells", [])) for r in L if r["family"] == "form")
    st["form_fields"] = sum(len(r["annotations"].get("fields", [])) for r in L)
    st["checkboxes"] = sum(len(r["annotations"].get("checkboxes", [])) for r in L)
    st["graph_nodes"] = sum(len(r["annotations"].get("nodes", [])) for r in L)
    st["graph_edges"] = sum(len(r["annotations"].get("edges", [])) for r in L)
    qa = [q for r in L for q in r["annotations"]["questions"]]
    st["questions"] = len(qa)
    st["questions_by_language"] = dict(collections.Counter(q["language"] for q in qa))
    st["questions_by_operation"] = dict(collections.Counter(q["operation"] for q in qa))
    st["values_printed_charts"] = sum(1 for r in L if r["family"] == "chart" and r["style"].get("values_printed"))
    st["charts"] = sum(1 for r in L if r["family"] == "chart")
    st["rotated_label_charts"] = sum(1 for r in L if r["render_info"].get("rotated_x_labels"))
    st["quality_flags"] = dict(collections.Counter(f for r in L for f in r["quality_flags"]))
    st["missing_annotation_rate"] = round(sum(1 for r in L if not r["annotations"]["ocr_lines"] or not r["annotations"]["questions"]) / len(L), 4)
    st["image_width_range"] = [min(r["image_size"][0] for r in L), max(r["image_size"][0] for r in L)]
    st["image_height_range"] = [min(r["image_size"][1] for r in L), max(r["image_size"][1] for r in L)]
    json.dump(st, open(os.path.join(ROOT, "quality/dataset_stats.json"), "w"), ensure_ascii=False, indent=1)
    with open(os.path.join(ROOT, "metadata/acquisition_summary.csv"), "w", newline="") as h:
        w = csv.writer(h); w.writerow(["subtype", "ar", "fr", "ar-fr", "total", "derived_degraded", "simulated_capture", "captured_real"])
        for sub in sorted(lang_sub):
            d = lang_sub[sub]
            w.writerow([sub, d.get("ar", 0), d.get("fr", 0), d.get("ar-fr", 0), sum(d.values()),
                        sum(1 for r in D if r["subtype"] == sub), sum(1 for r in S if r["subtype"] == sub), sum(1 for r in C if r["subtype"] == sub)])
    fig_dir = os.path.join(ROOT, "report/figures"); os.makedirs(fig_dir, exist_ok=True)
    hbar(collections.Counter(st["by_subtype"]), "Original samples per subtype", os.path.join(fig_dir, "subtype_counts.png"))
    hbar(collections.Counter(st["ocr_by_script"]), "Annotated text lines per script", os.path.join(fig_dir, "script_counts.png"))
    # gallery: one example per family x 2 languages
    pick, seen = [], set()
    for r in L:
        k = (r["family"], r["language"])
        if k not in seen and r["language"] in ("ar", "ar-fr" if r["family"] in ("chart", "diagram") else "fr") and "text_overlap" not in r["quality_flags"]:
            seen.add(k); pick.append(r)
    pick = sorted(pick, key=lambda r: ["chart", "table", "form", "diagram"].index(r["family"]))[:8]
    fig, axs = plt.subplots(2, 4, figsize=(12, 6.4), dpi=170)
    for ax, r in zip(axs.flat, pick):
        ax.imshow(Image.open(os.path.join(ROOT, r["relative_path"])).convert("RGB")); ax.axis("off")
        ax.set_title(f'{r["sample_id"]}  {r["subtype"]}  [{r["language"]}]', fontsize=7, color=INK)
    for ax in list(axs.flat)[len(pick):]:
        ax.axis("off")
    fig.tight_layout(); fig.savefig(os.path.join(fig_dir, "gallery.png")); plt.close(fig)
    print(json.dumps({k: st[k] for k in ("originals", "usable_originals", "derived_degraded", "ocr_lines", "marks", "questions")}))


if __name__ == "__main__":
    main()

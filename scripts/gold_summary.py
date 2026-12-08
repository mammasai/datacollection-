#!/usr/bin/env python3
"""Print a compact, human-readable summary of the gold for one or more samples (review helper).
Usage: python scripts/gold_summary.py DZI2S_000001 [DZI2S_000005 ...]
"""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def summ(r):
    c = r["annotations"]["structured"]; out = [f"== {r['sample_id']} {r['subtype']} [{r['language']}, {r['direction']}, {r['digit_style']}] flags={r['quality_flags']}",
                                               f"title: {c['title']}"]
    if r["family"] == "chart":
        if c["chart_type"] == "pie":
            out.append("slices: " + "; ".join(f"{s['label']}={s['percent_label']}" for s in c["slices"]))
        else:
            out.append(f"x: {c['x_axis']['title']} | y: {c['y_axis']['title']} ticks={c['y_axis']['tick_labels']} printed={r['style']['values_printed']}")
            cats = [k["label"] for k in c["x_axis"]["categories"]]
            for s in c["series"]:
                out.append(f"  {s['name']}: " + "; ".join(f"{a}={b}" for a, b in zip(cats, s["value_labels"])))
    elif r["family"] == "table":
        grid = {}
        for x in c["cells"]:
            grid.setdefault(x["row"], []).append(x["text"] + (f"[cs{x['colspan']}]" if x["colspan"] > 1 else "") + (f"[rs{x['rowspan']}]" if x["rowspan"] > 1 else ""))
        for k in sorted(grid):
            out.append("  | " + " | ".join(grid[k]))
    elif r["family"] == "form":
        for s in c["sections"]:
            out.append(f"  [{s['title']}] " + "; ".join(f"{f['key']}={f['value']}" for f in s["fields"]))
        if "line_items" in c:
            for it in c["line_items"]["items"]:
                out.append(f"  item {it['label']}: {it['qty_label']} x {it['unit_price_label']} = {it['amount_label']}")
            out.append("  totals: " + "; ".join(f"{f['key']}={f['value']}" for f in c["line_items"]["totals"]))
        out.append("  checkboxes: " + "; ".join(f"{b['label']}={'X' if b['checked'] else '-'}" for b in c["checkboxes"]))
    else:
        lab = {n["id"]: n["label"] for n in c["nodes"]}
        out.append("  edges: " + "; ".join(f"{lab[e['from']]} -> {lab[e['to']]}" + (f" ({e['label']})" if e["label"] else "") for e in c["edges"]))
    for q in r["annotations"]["questions"]:
        out.append(f"  Q: {q['question']} => {q['answer']}")
    return "\n".join(out)


if __name__ == "__main__":
    want = set(sys.argv[1:])
    for l in open(os.path.join(ROOT, "annotations/labels.jsonl"), encoding="utf-8"):
        r = json.loads(l)
        if r["sample_id"] in want:
            print(summ(r))

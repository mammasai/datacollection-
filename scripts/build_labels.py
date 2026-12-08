#!/usr/bin/env python3
"""Merge generation gold (sources) and DOM-measured layout into annotations/labels.jsonl.

Also writes metadata/manifest.csv and assigns stratified, deterministic splits.
Usage: python scripts/build_labels.py
"""
import csv
import glob
import hashlib
import json
import os
import re
import sys

from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
from i2s_common import COLLECTED_ON  # noqa: E402

AR = re.compile("[\u0621-\u064A\u0671-\u06D3]")  # Arabic letters only (Arabic-Indic digits are classified separately)
LAT = re.compile(r"[A-Za-zÀ-ÿ]")
TEXT_ROLES = {"title", "tick_label", "category_label", "value_label", "axis_title", "legend_label", "cell_text",
              "field_key", "field_value", "section_title", "checkbox_label", "header_text", "note", "node_text",
              "edge_label", "signature_label", "watermark"}


def script_of(t):
    a, l = bool(AR.search(t)), bool(LAT.search(t))
    if a and l:
        return "mixed"
    if a:
        return "arabic"
    if l:
        return "latin"
    if re.search(r"[٠-٩]", t):
        return "arabic_indic_digits"
    return "digits_symbols"


def lang_of(t):
    s = script_of(t)
    return {"arabic": "ar", "latin": "fr", "mixed": "ar+fr"}.get(s, "zxx")  # zxx = no linguistic content


def r2(b):
    return [round(v, 1) for v in b]


def split_for(sid, subtype):
    h = int(hashlib.sha256(f"{subtype}:{sid}".encode()).hexdigest(), 16) % 100
    return "train" if h < 70 else ("val" if h < 85 else "test")


def hierarchy(rec, by_ref):
    c = rec["content"]; fam = rec["family"]
    def node(t, ref=None, children=None, **kw):
        d = {"type": t}
        if ref is not None:
            d["ref"] = ref
            if ref in by_ref:
                d["bbox"] = by_ref[ref]
        d.update(kw)
        if children:
            d["children"] = children
        return d
    kids = [node("title", "title", text=c["title"])]
    if fam == "chart":
        if c["chart_type"] == "pie":
            kids.append(node("pie", children=[node("slice", f"slice:{s['key']}", label=s["label"], value=s["value"], percent=s["percent"]) for s in c["slices"]]))
        else:
            kids.append(node("category_axis", children=[node("category", f"cat:{k['key']}", label=k["label"]) for k in c["x_axis"]["categories"]], title=c["x_axis"]["title"]))
            kids.append(node("value_axis", title=c["y_axis"]["title"], min=c["y_axis"]["min"], max=c["y_axis"]["max"], ticks=c["y_axis"]["ticks"]))
            kids.append(node("plot", children=[node("series", None, name=s["name"], children=[
                node("mark", f"mark:{si}:{k['key']}", category=k["label"], value=v) for k, v in zip(c["x_axis"]["categories"], s["values"])])
                for si, s in enumerate(c["series"])]))
        if rec["style"].get("legend"):
            kids.append(node("legend"))
    elif fam == "table":
        kids.append(node("table", children=[node("cell", f"cell:{x['row']}:{x['col']}", row=x["row"], col=x["col"], text=x["text"]) for x in c["cells"]]))
    elif fam == "form":
        fi = 0; secs = []
        for si, s in enumerate(c["sections"]):
            fl = []
            for f in s["fields"]:
                fl.append(node("field", f"field:{fi}", key=f["key"], value=f["value"])); fi += 1
            secs.append(node("section", f"section:{si}", title=s["title"], children=fl))
        kids += secs
        if "line_items" in c:
            kids.append(node("line_items", children=[node("item", None, label=it["label"], qty=it["qty"], unit_price=it["unit_price"], amount=it["amount"]) for it in c["line_items"]["items"]]))
            kids.append(node("totals", children=[node("field", f"total:{j}", key=f["key"], value=f["value"]) for j, f in enumerate(c["line_items"]["totals"])]))
        kids.append(node("checkbox_group", children=[node("checkbox", f"checkbox:{i}", label=b["label"], checked=b["checked"]) for i, b in enumerate(c["checkboxes"])]))
    else:
        kids.append(node("graph", children=[node("node", f"node:{n['id']}", id=n["id"], label=n["label"], kind=n.get("kind")) for n in c["nodes"]]))
    return node("document", None, family=fam, subtype=rec["subtype"], children=kids)


def build(rec, lay):
    sid = rec["sample_id"]
    els = lay["elements"]
    ocr, marks, cells, fields, cbs, nodes = [], [], [], [], [], []
    by_ref = {}
    for e in els:
        if e["role"] in ("mark", "cell", "node", "checkbox", "field", "section", "item_cell", "edge"):
            by_ref.setdefault(e["ref"], r2(e["bbox"]))
    li = 0
    for e in els:
        if e["role"] in TEXT_ROLES and e.get("text", "").strip():
            t = e["text"]
            ocr.append({"line_id": li, "text": t, "bbox": r2(e["bbox"]), "quad": [r2(q) for q in e["quad"]], "role": e["role"], "ref": e["ref"],
                        "part": e["part"], "script": script_of(t), "language": lang_of(t)})
            li += 1
    by_ref.setdefault("title", ocr[0]["bbox"] if ocr and ocr[0]["role"] == "title" else None)
    c = rec["content"]
    if rec["family"] == "chart":
        for e in els:
            if e["role"] == "mark":
                ref = e["ref"]
                if ref.startswith("slice:"):
                    marks.append({"ref": ref, "type": "slice", "category_key": ref[6:], "value": e["value"], "bbox": r2(e["bbox"])})
                else:
                    _, si, key = ref.split(":", 2)
                    marks.append({"ref": ref, "type": "bar" if c["chart_type"].startswith("bar") else "point",
                                  "series_index": int(si), "category_key": key, "value": e["value"], "bbox": r2(e["bbox"])})
    if rec["family"] == "table":
        for x in c["cells"]:
            ref = f"cell:{x['row']}:{x['col']}"
            cells.append(dict(x, ref=ref, bbox=by_ref.get(ref)))
    if rec["family"] == "form":
        flat = [f for s in c["sections"] for f in s["fields"]]
        refs = [f"field:{i}" for i in range(len(flat))]
        if "line_items" in c:
            flat += c["line_items"]["totals"]; refs += [f"total:{j}" for j in range(len(c["line_items"]["totals"]))]
            cols = c["line_items"]["columns"]
            for j, h in enumerate(cols):
                ref = f"item:h:{j}"
                cells.append({"ref": ref, "row": 0, "col": j, "rowspan": 1, "colspan": 1, "text": h, "is_header": True, "value": None, "bbox": by_ref.get(ref)})
            for i, it in enumerate(c["line_items"]["items"]):
                vals = [(it["label"], None), (it["qty_label"], it["qty"]), (it["unit_price_label"], it["unit_price"]), (it["amount_label"], it["amount"])]
                for j, (t, v) in enumerate(vals):
                    ref = f"item:{i}:{j}"
                    cells.append({"ref": ref, "row": i + 1, "col": j, "rowspan": 1, "colspan": 1, "text": t, "is_header": False, "value": v, "bbox": by_ref.get(ref)})
        for f, ref in zip(flat, refs):
            kb = [o["bbox"] for o in ocr if o["ref"] == ref and o["role"] == "field_key"]
            vb = [o["bbox"] for o in ocr if o["ref"] == ref and o["role"] == "field_value"]
            fields.append({"ref": ref, "key": f["key"], "value": f["value"], "value_normalized": f["value_normalized"],
                           "value_type": f["value_type"], "field_bbox": by_ref.get(ref), "key_bboxes": kb, "value_bboxes": vb})
        for i, b in enumerate(c["checkboxes"]):
            ref = f"checkbox:{i}"
            cbs.append({"ref": ref, "label": b["label"], "checked": b["checked"], "box_bbox": by_ref.get(ref)})
    if rec["family"] == "diagram":
        for n in c["nodes"]:
            ref = f"node:{n['id']}"
            nodes.append(dict(n, ref=ref, bbox=by_ref.get(ref)))
    ann = {"structured": c, "ocr_lines": ocr, "hierarchy": hierarchy(rec, by_ref), "questions": rec["qa"]}
    if rec["family"] == "chart":
        ann["data_table"] = c["data_table"]; ann["marks"] = marks
    if cells:
        ann["cells"] = cells
    if fields:
        ann["fields"] = fields; ann["checkboxes"] = cbs
    if nodes:
        ann["nodes"] = nodes; ann["edges"] = [dict(e, bbox=by_ref.get(f"edge:{e['from']}->{e['to']}")) for e in c["edges"]]
    return {
        "sample_id": sid,
        "modality": "image",
        "relative_path": f"data/originals/images/{sid}.png",
        "source_json": f"data/originals/sources/{sid}.json",
        "render_html": f"data/originals/html/{sid}.html",
        "collected_on": COLLECTED_ON,
        "capture_context": "digital_render",
        "family": rec["family"], "subtype": rec["subtype"],
        "language": rec["language"], "direction": rec["direction"],
        "number_locale": rec["number_locale"], "digit_style": rec["digit_style"],
        "image_size": list(Image.open(os.path.join(ROOT, "data/originals/images", sid + ".png")).size),
        "style": rec["style"], "render_info": lay["render_info"],
        "annotations": ann,
        "verified": False,              # set to true by scripts/qc_checks.py when every automated check passes
        "human_review": None,           # filled from quality/reviewed_sample_ids.csv by scripts/compute_agreement.py
        "split": split_for(sid, rec["subtype"]),
        "rights_status": "original_work",
        "content_is_fictional": True,
        "quality_flags": [],
    }


def main():
    out = []
    for f in sorted(glob.glob(os.path.join(ROOT, "data/originals/sources/*.json"))):
        rec = json.load(open(f, encoding="utf-8"))
        lay = json.load(open(os.path.join(ROOT, "annotations/layout", rec["sample_id"] + ".json"), encoding="utf-8"))
        out.append(build(rec, lay))
    with open(os.path.join(ROOT, "annotations/labels.jsonl"), "w", encoding="utf-8") as h:
        for r in out:
            h.write(json.dumps(r, ensure_ascii=False) + "\n")
    with open(os.path.join(ROOT, "metadata/manifest.csv"), "w", newline="", encoding="utf-8") as h:
        w = csv.writer(h)
        w.writerow(["sample_id", "relative_path", "family", "subtype", "language", "direction", "digit_style",
                    "width", "height", "n_text_lines", "n_questions", "split", "collected_on", "capture_context", "rights_status"])
        for r in out:
            w.writerow([r["sample_id"], r["relative_path"], r["family"], r["subtype"], r["language"], r["direction"],
                        r["digit_style"], *r["image_size"], len(r["annotations"]["ocr_lines"]),
                        len(r["annotations"]["questions"]), r["split"], r["collected_on"], r["capture_context"], r["rights_status"]])
    print("labels:", len(out))


if __name__ == "__main__":
    main()

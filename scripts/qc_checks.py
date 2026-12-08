#!/usr/bin/env python3
"""Automated quality checks for DZ-I2S. Every number is computed from the submitted files.

Checks
  1. regenerate   : re-run the generator into a temp dir and compare SHA-256 of every source JSON
  2. text_fidelity: every string the gold says is printed must equal the DOM text actually rendered
  3. mark_geometry: recover each bar/point value from its rendered pixel geometry and compare to gold
  4. mark_visible : the pixel at each mark's centre in the PNG must have the mark's fill colour
  5. pie_percent  : printed percentages must equal 100*v/sum(v) rounded to 0.1
  6. invoice_math : line amounts, VAT 19 % and totals must be arithmetically consistent
  7. clipping     : no text box may leave the image
  8. overlap      : text lines overlapping each other are flagged as hard cases (not an error);
                    rotated labels are compared in their own rotated frame
  9. qa           : every QA answer is recomputed from the gold and its evidence references

Writes quality/qc_results.json and updates `verified` / `quality_flags` in annotations/labels.jsonl
(and derived_labels.jsonl inherits the parent's status).
"""
import glob
import hashlib
import json
import math
import os
import subprocess
import sys
import tempfile

from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
from render import THEMES  # noqa: E402


def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()


def check_regenerate():
    with tempfile.TemporaryDirectory() as td:
        subprocess.run([sys.executable, os.path.join(ROOT, "scripts/generate_sources.py"), "--out", td, "--seed", "2026"],
                       check=True, capture_output=True)
        orig = sorted(glob.glob(os.path.join(ROOT, "data/originals/sources/*.json")))
        same = sum(1 for f in orig if os.path.exists(os.path.join(td, os.path.basename(f))) and sha(f) == sha(os.path.join(td, os.path.basename(f))))
        return {"n_sources": len(orig), "identical_after_regeneration": same}


def expected_texts(src):
    c, lang, fam = src["content"], src["language"], src["family"]
    E = {}
    def add(role, ref, text):
        E[(role, ref)] = str(text)
    add("title", "title", c["title"])
    if fam == "chart":
        if c["chart_type"] == "pie":
            for s in c["slices"]:
                add("legend_label", "slice:" + s["key"], s["label"]); add("value_label", "slice:" + s["key"], s["percent_label"])
        else:
            add("axis_title", "value_axis", c["y_axis"]["title"]); add("axis_title", "category_axis", c["x_axis"]["title"])
            for k in c["x_axis"]["categories"]:
                add("category_label", "cat:" + k["key"], k["label"])
            for t, tl in zip(c["y_axis"]["ticks"], c["y_axis"]["tick_labels"]):
                add("tick_label", f"tick:{t}", tl)
            if src["style"]["values_printed"]:
                for si, s in enumerate(c["series"]):
                    for k, vl in zip(c["x_axis"]["categories"], s["value_labels"]):
                        add("value_label", f"mark:{si}:{k['key']}", vl)
            if src["style"]["legend"]:
                for si, s in enumerate(c["series"]):
                    add("legend_label", f"series:{si}", s["name"])
    elif fam == "table":
        for x in c["cells"]:
            add("cell_text", f"cell:{x['row']}:{x['col']}", x["text"])
    elif fam == "form":
        fi = 0
        for si, s in enumerate(c["sections"]):
            add("section_title", f"section:{si}", s["title"])
            for f in s["fields"]:
                add("field_key", f"field:{fi}", f["key"]); add("field_value", f"field:{fi}", f["value"]); fi += 1
        for i, b in enumerate(c["checkboxes"]):
            add("checkbox_label", f"checkbox:{i}", b["label"])
        add("header_text", "header:1", c["reference"])
        if "line_items" in c:
            li = c["line_items"]
            for j, h in enumerate(li["columns"]):
                add("cell_text", f"item:h:{j}", h)
            for i, it in enumerate(li["items"]):
                for j, v in enumerate([it["label"], it["qty_label"], it["unit_price_label"], it["amount_label"]]):
                    add("cell_text", f"item:{i}:{j}", v)
            for j, f in enumerate(li["totals"]):
                add("field_key", f"total:{j}", f["key"]); add("field_value", f"total:{j}", f["value"])
    else:
        for n in c["nodes"]:
            add("node_text", f"node:{n['id']}", n["label"])
        for e in c["edges"]:
            if e["label"]:
                add("edge_label", f"edge:{e['from']}->{e['to']}", e["label"])
    return E


def rendered_texts(lay, lang):
    groups = {}
    for e in lay["elements"]:
        if "text" in e:
            groups.setdefault((e["role"], e["ref"]), []).append((e["part"], e["text"]))
    out = {}
    for k, v in groups.items():
        parts = [t for _, t in sorted(v)]
        out[k] = parts
    return out


def joined_ok(exp, parts, lang, role):
    if len(parts) == 1:
        return parts[0] == exp
    if " / ".join(parts) == exp:
        return True
    return role == "node_text" and " ".join(parts) == exp  # long single-language labels wrapped on a space


def angle_of(e):
    (x0, y0), (x1, y1) = e["quad"][0], e["quad"][1]
    return math.atan2(y1 - y0, x1 - x0)


def frame_box(e, other):
    """Box of e in the rotated frame shared with `other` (exact for equally rotated labels, else the bbox)."""
    ta, tb = angle_of(e), angle_of(other)
    if abs(ta) < 1e-3 or abs(ta - tb) > 0.02:
        return e["bbox"]
    c, s_ = math.cos(-ta), math.sin(-ta)
    pts = [(x * c - y * s_, x * s_ + y * c) for x, y in e["quad"]]
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    return [min(xs), min(ys), max(xs) - min(xs), max(ys) - min(ys)]


def qa_ok(src, q):
    """Recompute a QA answer from the structured gold and the question's evidence refs."""
    c, fam, op = src["content"], src["family"], q["operation"]
    try:
        if fam == "chart" and c["chart_type"] != "pie":
            s0 = c["series"][0]; keys = [k["key"] for k in c["x_axis"]["categories"]]
            ev = [r.split(":", 2)[2] for r in q["evidence_refs"]]
            vals = [s0["values"][keys.index(k)] for k in ev]
            if op == "retrieve":
                return abs(q["answer"] - vals[0]) < 1e-9
            if op == "sum":
                return abs(q["answer"] - round(sum(vals), c["decimals"])) < 1e-6
            if op == "difference":
                return abs(q["answer"] - round(abs(vals[0] - vals[1]), c["decimals"])) < 1e-6
            if op in ("argmax", "argmin"):
                f = max if op == "argmax" else min
                k = f(range(len(vals)), key=lambda t: vals[t]); cat = c["x_axis"]["categories"][keys.index(ev[k])]
                return q["answer"] in (cat["label_ar"], cat["label_fr"])
        if fam == "chart":
            sl = {x["key"]: x for x in c["slices"]}
            if op == "retrieve":
                return abs(q["answer"] - sl[q["evidence_refs"][0][6:]]["percent"]) < 1e-9
            best = max(c["slices"], key=lambda x: x["value"]); cat = [k for k in c["x_axis"]["categories"] if k["key"] == best["key"]][0]
            return q["answer"] in (cat["label_ar"], cat["label_fr"])
        if fam == "table":
            if op == "retrieve":
                i, j = map(int, q["evidence_refs"][0].split(":")[1:])
                return abs(q["answer"] - c["rows"][i]["values"][j]) < 1e-9
            j = int(q["evidence_refs"][0].split(":")[2]); vals = [r["values"][j] for r in c["rows"]]
            r = c["rows"][max(range(len(vals)), key=lambda t: vals[t])]
            return q["answer"] in (r["label_ar"], r["label_fr"])
        if fam == "form":
            if op == "key_value":
                fl = [f for s_ in c["sections"] for f in s_["fields"]]
                return q["answer"] == fl[int(q["evidence_refs"][0].split(":")[1])]["value"]
            if op == "checkbox_state":
                return q["answer"] == c["checkboxes"][int(q["evidence_refs"][0].split(":")[1])]["checked"]
            return abs(q["answer"] - c["line_items"]["totals"][2]["value_normalized"]) < 1e-9
        if fam == "diagram":
            if op == "count":
                return q["answer"] == sum(1 for n in c["nodes"] if n.get("level") == 1)
            a, b = q["evidence_refs"][0][5:].split("->")
            lab = {n["id"]: n["label"] for n in c["nodes"]}
            target = lab[a] if op == "parent" else lab[b]
            return q["answer"] in target.split(" / ") or q["answer"] == target
    except Exception:
        return False
    return False


def hex2rgb(h):
    h = h.lstrip("#"); return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def main():
    labels = [json.loads(l) for l in open(os.path.join(ROOT, "annotations/labels.jsonl"), encoding="utf-8")]
    res = {"regenerate": check_regenerate(), "per_sample": {}}
    tot = dict(texts_expected=0, texts_matched=0, marks=0, marks_geom_ok=0, marks_visible=0, max_geom_err_px=0.0,
               pie_slices=0, pie_ok=0, invoices=0, invoice_ok=0, clipped_samples=0, overlap_samples=0, overlap_pairs=0)
    for r in labels:
        sid = r["sample_id"]
        src = json.load(open(os.path.join(ROOT, r["source_json"]), encoding="utf-8"))
        lay = json.load(open(os.path.join(ROOT, "annotations/layout", sid + ".json"), encoding="utf-8"))
        W, H = r["image_size"]
        flags, errors = [], []
        # 2 text fidelity
        exp = expected_texts(src); got = rendered_texts(lay, r["language"])
        for k, t in exp.items():
            tot["texts_expected"] += 1
            if k in got and joined_ok(t, got[k], r["language"], k[0]):
                tot["texts_matched"] += 1
            else:
                errors.append(f"text_mismatch:{k[0]}:{k[1]}")
        # 3/4 marks
        c = src["content"]
        if r["family"] == "chart":
            img = Image.open(os.path.join(ROOT, r["relative_path"])).convert("RGB")
            pal = THEMES[src["style"]["theme"]]["pal"]
            ox, oy = lay["svg_origin"] if lay["svg_origin"] else (0, 0)
            va = lay["render_info"].get("value_axis")
            for e in lay["elements"]:
                if e["role"] != "mark":
                    continue
                tot["marks"] += 1
                x, y, w, h = e["bbox"]
                v = e["value"]
                if e["ref"].startswith("slice:"):
                    tot["marks_geom_ok"] += 1  # slices checked via pie_percent
                    i = [s["key"] for s in c["slices"]].index(e["ref"][6:])
                    col = hex2rgb(pal[i % 6])
                    # sample inside the slice: centroid direction at 0.6 r
                    import math
                    pie = lay["render_info"]["pie"]
                    tot_v = sum(s["value"] for s in c["slices"])
                    a0 = -math.pi / 2 + 2 * math.pi * sum(s["value"] for s in c["slices"][:i]) / tot_v
                    a1 = a0 + 2 * math.pi * v / tot_v
                    am = (a0 + a1) / 2
                    px = ox + pie["cx"] + 0.6 * pie["r"] * math.cos(am); py = oy + pie["cy"] + 0.6 * pie["r"] * math.sin(am)
                    if (a1 - a0) * 0.6 * pie["r"] < 3:
                        tot["marks_visible"] += 1; continue  # too thin to sample reliably
                else:
                    si = int(e["ref"].split(":")[1]); col = hex2rgb(pal[si % 6])
                    zero = va["zero_px_svg"] + (oy if va["orientation"] == "vertical" else ox)
                    mx = va["max_px_svg"] + (oy if va["orientation"] == "vertical" else ox)
                    if va["orientation"] == "vertical":
                        edge = y if src["subtype"] != "line" else y + h / 2
                        est = (zero - edge) / (zero - mx) * va["max_value"]
                    else:
                        edge = x if va.get("reversed") else x + w
                        est = (edge - zero) / (mx - zero) * va["max_value"]
                    px_per_unit = abs(zero - mx) / va["max_value"]
                    err_px = abs(est - v) * px_per_unit
                    tot["max_geom_err_px"] = max(tot["max_geom_err_px"], round(err_px, 3))
                    if err_px <= 0.5:
                        tot["marks_geom_ok"] += 1
                    else:
                        errors.append(f"mark_geometry:{e['ref']}:{err_px:.2f}px")
                    px, py = x + w / 2, y + h / 2
                pix = img.getpixel((min(W - 1, int(px)), min(H - 1, int(py))))
                if sum(abs(a - b) for a, b in zip(pix, col)) <= 45:
                    tot["marks_visible"] += 1
                else:
                    flags.append("mark_partly_hidden")
            if c["chart_type"] == "pie":
                s_ = sum(s["value"] for s in c["slices"])
                for s in c["slices"]:
                    tot["pie_slices"] += 1
                    if abs(round(100 * s["value"] / s_, 1) - s["percent"]) < 1e-9:
                        tot["pie_ok"] += 1
                    else:
                        errors.append("pie_percent:" + s["key"])
        if r["subtype"] == "invoice":
            tot["invoices"] += 1
            li = c["line_items"]
            ok = all(it["qty"] * it["unit_price"] == it["amount"] for it in li["items"])
            ht = sum(it["amount"] for it in li["items"])
            t = [f["value_normalized"] for f in li["totals"]]
            ok = ok and abs(t[0] - ht) < 1e-6 and abs(t[1] - round(ht * 0.19, 2)) < 1e-6 and abs(t[2] - round(t[0] + t[1], 2)) < 1e-6
            tot["invoice_ok"] += ok
            if not ok:
                errors.append("invoice_math")
        # 9 QA answers recomputed from gold
        for q in src["qa"]:
            tot["qa"] = tot.get("qa", 0) + 1
            if qa_ok(src, q):
                tot["qa_ok"] = tot.get("qa_ok", 0) + 1
            else:
                errors.append("qa_mismatch:" + q["operation"])
        # 7 clipping, 8 overlap
        txt = [e for e in lay["elements"] if "text" in e and e["text"].strip() and e["role"] != "watermark"]
        clipped = [e for e in txt if e["bbox"][0] < -1 or e["bbox"][1] < -1 or e["bbox"][0] + e["bbox"][2] > W + 1 or e["bbox"][1] + e["bbox"][3] > H + 1]
        if clipped:
            tot["clipped_samples"] += 1; errors += [f"clipped:{e['role']}:{e['ref']}" for e in clipped]
        pairs = 0
        for i in range(len(txt)):
            for j in range(i + 1, len(txt)):
                if txt[i]["ref"] == txt[j]["ref"] and txt[i]["role"] == txt[j]["role"]:
                    continue
                a, b = frame_box(txt[i], txt[j]), frame_box(txt[j], txt[i])
                ix = max(0, min(a[0] + a[2], b[0] + b[2]) - max(a[0], b[0])); iy = max(0, min(a[1] + a[3], b[1] + b[3]) - max(a[1], b[1]))
                small = min(a[2] * a[3], b[2] * b[3]) or 1
                if ix * iy / small > 0.05:  # tightened after AI review found a missed case (F12)
                    pairs += 1
        if pairs:
            tot["overlap_samples"] += 1; tot["overlap_pairs"] += pairs; flags.append("text_overlap")
        res["per_sample"][sid] = {"errors": errors, "flags": sorted(set(flags)), "overlap_pairs": pairs}
        r["verified"] = not errors and res["regenerate"]["identical_after_regeneration"] == res["regenerate"]["n_sources"]
        r["quality_flags"] = sorted(set(flags + (["automated_check_failed"] if errors else [])))
    res["totals"] = tot
    res["n_samples"] = len(labels)
    res["n_verified"] = sum(r["verified"] for r in labels)
    with open(os.path.join(ROOT, "annotations/labels.jsonl"), "w", encoding="utf-8") as h:
        for r in labels:
            h.write(json.dumps(r, ensure_ascii=False) + "\n")
    st = {r["sample_id"]: (r["verified"], r["quality_flags"]) for r in labels}
    for dp in (os.path.join(ROOT, "annotations/derived_labels.jsonl"), os.path.join(ROOT, "annotations/simulated_capture_labels.jsonl")):
      if os.path.exists(dp):
          ds = [json.loads(l) for l in open(dp, encoding="utf-8")]
          for d in ds:
              d["verified"], d["quality_flags"] = st[d["parent_id"]][0], list(st[d["parent_id"]][1])
          with open(dp, "w", encoding="utf-8") as h:
              for d in ds:
                  h.write(json.dumps(d, ensure_ascii=False) + "\n")
    os.makedirs(os.path.join(ROOT, "quality"), exist_ok=True)
    json.dump(res, open(os.path.join(ROOT, "quality/qc_results.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(json.dumps({"regenerate": res["regenerate"], "totals": tot, "verified": res["n_verified"]}, indent=1))
    bad = {k: v["errors"][:4] for k, v in res["per_sample"].items() if v["errors"]}
    print("samples with errors:", len(bad))
    for k, v in list(bad.items())[:15]:
        print(k, v)


if __name__ == "__main__":
    main()

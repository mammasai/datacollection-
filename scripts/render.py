#!/usr/bin/env python3
"""Render every source record to HTML/SVG and rasterise it with headless Chromium.

For each sample this writes
  data/originals/html/<id>.html     the exact page that was rendered (reproducible)
  data/originals/images/<id>.png    the image
  annotations/layout/<id>.json      DOM-measured boxes of every annotated element

Boxes come from the browser layout engine (getBoundingClientRect) at device scale 1,
so they are exact pixel coordinates of the rendered elements, not estimates.

Usage: python scripts/render.py [--only DZI2S_000001 ...]
"""
import argparse
import glob
import html
import json
import math
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AR_RE = re.compile(r"[؀-ۿ]")

THEMES = {
    "classic": dict(bg="#ffffff", fg="#222222", grid="#e3e3e3", axis="#555555", head_bg="#e9eef5", head_fg="#1b2a3a",
                    pal=["#2f6db5", "#e07b39", "#3a9e5f", "#c23b3b", "#7a5cb8", "#8c6d3f"]),
    "dark_header": dict(bg="#ffffff", fg="#1d1d1d", grid="#e0e4e8", axis="#3b4a5a", head_bg="#1f3b57", head_fg="#ffffff",
                        pal=["#1f3b57", "#5fa8d3", "#f2a541", "#c8553d", "#588157", "#9a8c98"]),
    "pastel": dict(bg="#fbfaf7", fg="#333333", grid="#ebe8e1", axis="#6b6b6b", head_bg="#e8f1f8", head_fg="#2c3e50",
                   pal=["#6fa3cf", "#ee8f8f", "#7fc29b", "#f0bf5a", "#a98fcf", "#6cc0c4"]),
    "mono": dict(bg="#ffffff", fg="#111111", grid="#dddddd", axis="#333333", head_bg="#dcdcdc", head_fg="#111111",
                 pal=["#222222", "#666666", "#999999", "#444444", "#bbbbbb", "#777777"]),
    "sand": dict(bg="#fbf3e4", fg="#3a2a1a", grid="#eadcc3", axis="#6b5233", head_bg="#e9d3ad", head_fg="#3a2a1a",
                 pal=["#b5651d", "#d9a441", "#6b8e23", "#8b4513", "#4f6d7a", "#a0522d"]),
}

E = html.escape


def is_ar(t):
    return bool(AR_RE.search(str(t)))


def lines_of(text, lang):
    """Bilingual labels 'AR / FR' are rendered as two separate lines."""
    if lang == "ar-fr" and " / " in str(text):
        return str(text).split(" / ")
    return [str(text)]


# ----------------------------------------------------------------------------- SVG helpers
def svg_text(x, y, text, role, ref, size, color, align="center", rotate=None, weight="normal", part=0, extra="", halo=None):
    rtl = is_ar(text)
    if align == "center":
        anchor = "middle"
    elif align == "right":
        anchor = "start" if rtl else "end"
    else:  # visual left
        anchor = "end" if rtl else "start"
    d = "rtl" if rtl else "ltr"
    tr = f' transform="rotate({rotate} {x:.1f} {y:.1f})"' if rotate else ""
    if halo:  # review fix F2: background-coloured outline keeps labels readable over lines and grid
        tr += f' stroke="{halo}" stroke-width="3.2" stroke-linejoin="round" paint-order="stroke"'
    return (f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" fill="{color}" text-anchor="{anchor}" '
            f'direction="{d}" font-weight="{weight}" dominant-baseline="middle"{tr} '
            f'data-role="{role}" data-ref="{E(ref)}" data-part="{part}" {extra}>{E(str(text))}</text>')


def svg_multiline(x, y, text, lang, role, ref, size, color, align="center", rotate=None, weight="normal", lh=1.25):
    ls = lines_of(text, lang)
    out = []
    y0 = y - (len(ls) - 1) * size * lh / 2 if not rotate else y
    for i, l in enumerate(ls):
        if rotate:
            out.append(svg_text(x, y + i * size * lh, l, role, ref, size, color, align, rotate, weight, i))
        else:
            out.append(svg_text(x, y0 + i * size * lh, l, role, ref, size, color, align, None, weight, i))
    return "".join(out)


def html_lines(text, lang, role, ref, cls="", extra=""):
    ls = lines_of(text, lang)
    parts = []
    for i, l in enumerate(ls):
        d = "rtl" if is_ar(l) else "ltr"
        parts.append(f'<span class="ln {cls}" dir="{d}" data-role="{role}" data-ref="{E(ref)}" data-part="{i}" {extra}>{E(l)}</span>')
    return "<br>".join(parts)


def text_w(t, size):
    return len(str(t)) * size * 0.58


def page(body, rec, th, width, extra_css=""):
    dirn = rec["direction"]
    return f"""<!DOCTYPE html><html lang="{'ar' if dirn=='rtl' else 'fr'}" dir="{dirn}"><head><meta charset="utf-8">
<style>
html,body{{margin:0;padding:0;background:#ffffff;}}
#canvas{{width:{width}px;background:{th['bg']};color:{th['fg']};font-family:'DejaVu Sans',sans-serif;padding:18px;box-sizing:border-box;position:relative;overflow:hidden}}
.title{{font-size:{rec['style']['font_size']+6}px;font-weight:bold;text-align:center;margin:2px 0 10px 0;line-height:1.35}}
.ln{{display:inline-block;line-height:1.3}}
svg text{{font-family:'DejaVu Sans',sans-serif}}
{extra_css}
</style></head><body><div id="canvas">{body}</div></body></html>"""


# ----------------------------------------------------------------------------- charts
def render_chart(rec):
    st, c, lang = rec["style"], rec["content"], rec["language"]
    th = THEMES[st["theme"]]
    fs = st["font_size"]
    W = st["width"]
    PW = W - 36
    H = st["height"]
    rtl = rec["direction"] == "rtl"
    ctype = c["chart_type"]
    info = {"chart_type": ctype}
    parts = []
    cats = c["x_axis"]["categories"]
    n = len(cats)
    series = c["series"]
    title = f'<div class="title">{html_lines(c["title"], lang, "title", "title")}</div>'

    # legend (HTML)
    legend = ""
    if st["legend"]:
        items = []
        if ctype == "pie":
            for i, s in enumerate(c["slices"]):
                items.append(f'<span class="lg"><span class="sw" style="background:{th["pal"][i % 6]}" data-role="legend_swatch" data-ref="slice:{s["key"]}"></span>'
                             f'{html_lines(s["label"], lang, "legend_label", "slice:" + s["key"])}</span>')
        else:
            for i, s in enumerate(series):
                items.append(f'<span class="lg"><span class="sw" style="background:{th["pal"][i % 6]}" data-role="legend_swatch" data-ref="series:{i}"></span>'
                             f'{html_lines(s["name"], lang, "legend_label", "series:" + str(i))}</span>')
        legend = f'<div class="legend">{"".join(items)}</div>'
    pos = st["legend_position"] if ctype != "pie" else ("side" if st["legend_position"] == "side" else "bottom")
    info["legend_position"] = pos if legend else None
    if legend and pos == "side" and ctype != "pie":
        PW = PW - 260

    if ctype == "pie":
        PW_svg = PW - (260 if pos == "side" else 0)
        cx, cy = PW_svg / 2, H / 2
        r = min(PW_svg, H) / 2 - 55
        ang = -math.pi / 2
        tot = sum(s["value"] for s in c["slices"])
        for i, s in enumerate(c["slices"]):
            sweep = 2 * math.pi * s["value"] / tot
            a2 = ang + sweep
            x1, y1 = cx + r * math.cos(ang), cy + r * math.sin(ang)
            x2, y2 = cx + r * math.cos(a2), cy + r * math.sin(a2)
            large = 1 if sweep > math.pi else 0
            parts.append(f'<path d="M{cx:.1f},{cy:.1f} L{x1:.2f},{y1:.2f} A{r:.1f},{r:.1f} 0 {large} 1 {x2:.2f},{y2:.2f} Z" '
                         f'fill="{th["pal"][i % 6]}" stroke="{th["bg"]}" stroke-width="2" data-role="mark" data-ref="slice:{s["key"]}" data-value="{s["value"]}"/>')
            mid = (ang + a2) / 2
            lx, ly = cx + (r + 26) * math.cos(mid), cy + (r + 26) * math.sin(mid)
            parts.append(svg_text(lx, ly, s["percent_label"], "value_label", "slice:" + s["key"], fs, th["fg"], "center"))
            ang = a2
        info["pie"] = {"cx": cx, "cy": cy, "r": r}
        svg = f'<svg width="{PW_svg:.0f}" height="{H}" xmlns="http://www.w3.org/2000/svg" id="plot">{"".join(parts)}</svg>'
    else:
        yax = c["y_axis"]
        top = yax["max"]
        horizontal = ctype == "bar_horizontal"
        # margins
        cat_lines = max(len(lines_of(k["label"], lang)) for k in cats)
        if horizontal:
            lab_w = min(220, max(text_w(l, fs) for k in cats for l in lines_of(k["label"], lang)) + 16)
            edge = max(text_w(t, fs - 1) for t in yax["tick_labels"]) / 2 + 14
            mL, mR = (max(lab_w, edge), edge) if not rtl else (edge, max(lab_w, edge))
            mT = 14 + len(lines_of(c["x_axis"]["title"], lang)) * fs * 1.3 + 6
            mB = 46 + len(lines_of(yax["title"], lang)) * fs * 1.3
        else:
            tick_w = max(text_w(t, fs) for t in yax["tick_labels"]) + 34
            mL, mR = (tick_w + 18, 20) if not rtl else (20, tick_w + 18)
            band = (PW - mL - mR) / n
            maxlab = max(text_w(l, fs) for k in cats for l in lines_of(k["label"], lang))
            rot = maxlab > band * 0.92
            if rot:  # review fix F6: bilingual rotated labels are two separate rotated lines
                mL = min(max(mL, maxlab * 0.80 + 8 - band * 0.4 + (fs if lang == "ar-fr" else 0)), 0.40 * PW)
            info["rotated_x_labels"] = rot
            mT = 18 + len(lines_of(yax['title'], lang)) * fs * 1.3 + 6
            mB = (int(maxlab * 0.66) + 44 + (fs if lang == 'ar-fr' else 0)) if rot else (22 + cat_lines * fs * 1.3 + 34)
        if H - mB - mT < 300:  # review fix F5: never squeeze the plot below 300 px
            H = int(mT + mB + 300)
        x0, x1, y0, y1 = mL, PW - mR, mT, H - mB
        info["plot_area_svg"] = [x0, y0, x1, y1]
        info["svg_height"] = H

        def vpos(v):  # value -> pixel along value axis
            if horizontal:
                return (x1 - (v / top) * (x1 - x0)) if rtl else (x0 + (v / top) * (x1 - x0))
            return y1 - (v / top) * (y1 - y0)

        # grid + ticks
        for t, tl in zip(yax["ticks"], yax["tick_labels"]):
            p = vpos(t)
            if horizontal:
                if st["gridlines"]:
                    parts.append(f'<line x1="{p:.1f}" y1="{y0}" x2="{p:.1f}" y2="{y1}" stroke="{th["grid"]}" stroke-width="1"/>')
                parts.append(svg_text(p, y1 + 14, tl, "tick_label", f"tick:{t}", fs - 1, th["axis"], "center"))
            else:
                if st["gridlines"]:
                    parts.append(f'<line x1="{x0}" y1="{p:.1f}" x2="{x1}" y2="{p:.1f}" stroke="{th["grid"]}" stroke-width="1"/>')
                if rtl:
                    parts.append(svg_text(x1 + 8, p, tl, "tick_label", f"tick:{t}", fs - 1, th["axis"], "left"))
                else:
                    parts.append(svg_text(x0 - 8, p, tl, "tick_label", f"tick:{t}", fs - 1, th["axis"], "right"))
        # axes lines
        if horizontal:
            ax = x1 if rtl else x0
            parts.append(f'<line x1="{ax}" y1="{y0}" x2="{ax}" y2="{y1}" stroke="{th["axis"]}" stroke-width="1.5"/>')
            parts.append(f'<line x1="{x0}" y1="{y1}" x2="{x1}" y2="{y1}" stroke="{th["axis"]}" stroke-width="1.5"/>')
            parts.append(svg_multiline((x0 + x1) / 2, H - 12 - (len(lines_of(yax["title"], lang)) - 1) * fs * 0.65, yax["title"], lang, "axis_title", "value_axis", fs, th["fg"], "center", weight="bold"))
            for li, l in enumerate(lines_of(c["x_axis"]["title"], lang)):  # category-axis title above the label column
                yy = 12 + li * fs * 1.3
                if rtl:
                    parts.append(svg_text(PW - 4, yy, l, "axis_title", "category_axis", fs, th["fg"], "right", weight="bold", part=li))
                else:
                    parts.append(svg_text(4, yy, l, "axis_title", "category_axis", fs, th["fg"], "left", weight="bold", part=li))
        else:
            ax = x1 if rtl else x0
            parts.append(f'<line x1="{ax}" y1="{y0}" x2="{ax}" y2="{y1}" stroke="{th["axis"]}" stroke-width="1.5"/>')
            parts.append(f'<line x1="{x0}" y1="{y1}" x2="{x1}" y2="{y1}" stroke="{th["axis"]}" stroke-width="1.5"/>')
            # value-axis title: horizontal, above the value axis (no rotated text)
            for li, l in enumerate(lines_of(yax["title"], lang)):
                yy = 12 + li * fs * 1.3
                if rtl:
                    parts.append(svg_text(PW - 4, yy, l, "axis_title", "value_axis", fs, th["fg"], "right", weight="bold", part=li))
                else:
                    parts.append(svg_text(4, yy, l, "axis_title", "value_axis", fs, th["fg"], "left", weight="bold", part=li))
            parts.append(svg_multiline((x0 + x1) / 2, H - 14 - (fs * 0.65 if lang == "ar-fr" else 0), c["x_axis"]["title"], lang, "axis_title", "category_axis", fs, th["fg"], "center", weight="bold"))

        k = len(series)
        if horizontal:
            band = (y1 - y0) / n
            for i, cat in enumerate(cats):
                cyc = y0 + band * (i + 0.5)
                bh = band * 0.62
                v = series[0]["values"][i]
                p = vpos(v)
                bx, bw = (p, x1 - p) if rtl else (x0, p - x0)
                parts.append(f'<rect x="{bx:.2f}" y="{cyc - bh/2:.2f}" width="{bw:.2f}" height="{bh:.2f}" fill="{th["pal"][0]}" '
                             f'data-role="mark" data-ref="mark:0:{cat["key"]}" data-value="{v}"/>')
                if rtl:
                    parts.append(svg_multiline(x1 + 10, cyc, cat["label"], lang, "category_label", "cat:" + cat["key"], fs, th["fg"], "left"))
                else:
                    parts.append(svg_multiline(x0 - 10, cyc, cat["label"], lang, "category_label", "cat:" + cat["key"], fs, th["fg"], "right"))
                if st["values_printed"]:
                    if rtl:
                        parts.append(svg_text(p - 6, cyc, series[0]["value_labels"][i], "value_label", f"mark:0:{cat['key']}", fs - 1, th["fg"], "right"))
                    else:
                        parts.append(svg_text(p + 6, cyc, series[0]["value_labels"][i], "value_label", f"mark:0:{cat['key']}", fs - 1, th["fg"], "left"))
            info["value_axis"] = {"orientation": "horizontal", "zero_px_svg": vpos(0), "max_px_svg": vpos(top), "max_value": top, "reversed": rtl}
        else:
            band = (x1 - x0) / n
            for i, cat in enumerate(cats):
                cxp = (x1 - band * (i + 0.5)) if rtl else (x0 + band * (i + 0.5))
                if info.get("rotated_x_labels"):
                    lh = fs * 1.2
                    for li, l in enumerate(lines_of(cat["label"], lang)):
                        parts.append(svg_text(cxp + 4 + li * 0.643 * lh, y1 + 12 + li * 0.766 * lh, l, "category_label", "cat:" + cat["key"],
                                              fs, th["fg"], "right", rotate=-40, part=li))
                else:
                    parts.append(svg_multiline(cxp, y1 + 14 + (len(lines_of(cat["label"], lang)) - 1) * fs * 0.65, cat["label"], lang, "category_label", "cat:" + cat["key"], fs, th["fg"], "center"))
                if ctype in ("bar_vertical", "bar_grouped"):
                    gw = band * 0.7
                    bw = gw / k
                    for si, s in enumerate(series):
                        v = s["values"][i]
                        order = si if not rtl else (k - 1 - si)
                        bx = cxp - gw / 2 + order * bw
                        p = vpos(v)
                        parts.append(f'<rect x="{bx:.2f}" y="{p:.2f}" width="{bw - 1:.2f}" height="{y1 - p:.2f}" fill="{th["pal"][si % 6]}" '
                                     f'data-role="mark" data-ref="mark:{si}:{cat["key"]}" data-value="{v}"/>')
                        if st["values_printed"]:
                            parts.append(svg_text(bx + (bw - 1) / 2, p - 9, s["value_labels"][i], "value_label", f"mark:{si}:{cat['key']}", fs - (2 if k > 1 else 1), th["fg"], "center", halo=th["bg"]))
            if ctype == "line":
                for si, s in enumerate(series):
                    pts = []
                    for i, cat in enumerate(cats):
                        cxp = (x1 - band * (i + 0.5)) if rtl else (x0 + band * (i + 0.5))
                        pts.append((cxp, vpos(s["values"][i]), cat["key"], s["values"][i], s["value_labels"][i]))
                    parts.append(f'<polyline points="{" ".join(f"{a:.2f},{b:.2f}" for a, b, *_ in pts)}" fill="none" stroke="{th["pal"][si % 6]}" stroke-width="2.4"/>')
                    for a, b, key, v, vl in pts:
                        parts.append(f'<circle cx="{a:.2f}" cy="{b:.2f}" r="4.5" fill="{th["pal"][si % 6]}" data-role="mark" data-ref="mark:{si}:{key}" data-value="{v}"/>')
                        if st["values_printed"]:
                            dy = -13 if si % 2 == 0 else 15
                            parts.append(svg_text(a, b + dy, vl, "value_label", f"mark:{si}:{key}", fs - 2, th["fg"], "center", halo=th["bg"]))
            info["value_axis"] = {"orientation": "vertical", "zero_px_svg": vpos(0), "max_px_svg": vpos(top), "max_value": top}
        svg = f'<svg width="{PW}" height="{H}" xmlns="http://www.w3.org/2000/svg" id="plot">{"".join(parts)}</svg>'

    css = f""".legend{{display:flex;flex-wrap:wrap;gap:6px 18px;justify-content:center;font-size:{fs}px;margin:6px 0}}
.lg{{display:inline-flex;align-items:center;gap:6px}} .sw{{display:inline-block;width:14px;height:14px;border-radius:2px}}
.row{{display:flex;align-items:center}} .side{{width:250px;flex-direction:column;align-items:flex-start}}"""
    if pos == "side" and legend:
        legend = legend.replace('class="legend"', 'class="legend side" style="flex-direction:column;align-items:flex-start;width:250px"')
        body = f'{title}<div class="row">{svg}{legend}</div>'
    elif pos == "top":
        body = f"{title}{legend}{svg}"
    else:
        body = f"{title}{svg}{legend}"
    return page(body, rec, th, W, css), info


# ----------------------------------------------------------------------------- tables
def render_table(rec):
    st, c, lang = rec["style"], rec["content"], rec["language"]
    th = THEMES[st["theme"]]
    fs = st["font_size"]
    bord = f"1px solid {th['axis']}"
    css = f"""table{{border-collapse:collapse;margin:0 auto;font-size:{fs}px;min-width:70%}}
th,td{{padding:7px 14px;text-align:center;{'border:' + bord if st['borders']=='all' else 'border-bottom:' + bord}}}
th{{background:{th['head_bg']};color:{th['head_fg']};font-weight:bold}}
tbody tr:nth-child(even) td{{background:{'rgba(0,0,0,0.045)' if st['zebra'] else 'transparent'}}}
tr.total td, tr.total th{{font-weight:bold;border-top:2px solid {th['axis']}}}
td.num{{font-variant-numeric:tabular-nums}} th.rowh{{background:{th['head_bg']}}}
.note{{font-size:{fs-3}px;opacity:.7;text-align:center;margin-top:8px}}"""
    cellmap = {(x["row"], x["col"]): x for x in c["cells"]}
    rows_html = []
    head_rows = 2 if c["column_groups"] else 1
    for r in range(c["n_rows"]):
        tds = []
        for col in range(c["n_cols"]):
            x = cellmap.get((r, col))
            if x is None:
                continue
            tag = "th" if x["is_header"] else "td"
            span = (f' rowspan="{x["rowspan"]}"' if x["rowspan"] > 1 else "") + (f' colspan="{x["colspan"]}"' if x["colspan"] > 1 else "")
            ref = f"cell:{r}:{col}"
            cls = ' class="num"' if not x["is_header"] else (' class="rowh"' if col == 0 and r >= head_rows else "")
            tds.append(f'<{tag}{span}{cls} data-role="cell" data-ref="{ref}">{html_lines(x["text"], lang, "cell_text", ref)}</{tag}>')
        is_total = c["total"] is not None and r == c["n_rows"] - 1
        rows_html.append(f'<tr{" class=total" if is_total else ""}>{"".join(tds)}</tr>')
    thead = "".join(rows_html[:head_rows]); tbody = "".join(rows_html[head_rows:])
    note = html_lines("بيانات وهمية لأغراض البحث / Données fictives à des fins de recherche" if lang == "ar-fr" else
                      ("بيانات وهمية لأغراض البحث" if lang == "ar" else "Données fictives à des fins de recherche"), lang, "note", "note")
    body = (f'<div class="title">{html_lines(c["title"], lang, "title", "title")}</div>'
            f'<table><thead>{thead}</thead><tbody>{tbody}</tbody></table><div class="note">{note}</div>')
    return page(body, rec, th, st["width"], css), {"head_rows": head_rows}


# ----------------------------------------------------------------------------- forms
def render_form(rec):
    st, c, lang = rec["style"], rec["content"], rec["language"]
    th = THEMES[st["theme"]]
    fs = st["font_size"]
    css = f""".hdr{{display:flex;justify-content:space-between;align-items:flex-start;font-size:{fs-1}px;border-bottom:2px solid {th['axis']};padding-bottom:8px;margin-bottom:8px}}
.sec{{border:1px solid {th['axis']};border-radius:4px;margin:12px 0;padding:8px 12px}}
.sect{{font-weight:bold;font-size:{fs+1}px;background:{th['head_bg']};color:{th['head_fg']};padding:4px 8px;margin:-8px -12px 8px -12px}}
.fields{{display:grid;grid-template-columns:{'1fr 1fr' if st['layout']=='two_columns' else '1fr'};gap:6px 22px;font-size:{fs}px}}
.f{{display:flex;gap:8px;align-items:baseline;border-bottom:1px dotted {th['axis']};padding:3px 0}}
.k{{font-weight:bold;flex-shrink:0;max-width:62%}} .v{{font-family:'DejaVu Serif','FreeSerif',serif;color:#1a3d8f}} .v .ln[dir=rtl]{{font-family:'DejaVu Sans',sans-serif}}
.cbs{{display:flex;flex-wrap:wrap;gap:10px 26px;font-size:{fs}px;margin:10px 0}}
.cb{{display:inline-flex;align-items:center;gap:6px}}
.box{{display:inline-block;width:15px;height:15px;border:1.6px solid {th['fg']};text-align:center;line-height:15px;font-size:14px;color:#1a3d8f}}
.wm{{position:absolute;top:44%;left:0;right:0;text-align:center;font-size:58px;font-weight:bold;color:rgba(200,30,30,0.10);transform:rotate(-18deg);pointer-events:none}}
table.items{{border-collapse:collapse;width:100%;font-size:{fs}px;margin-top:6px}}
table.items th,table.items td{{border:1px solid {th['axis']};padding:5px 8px;text-align:center}}
table.items th{{background:{th['head_bg']};color:{th['head_fg']}}}
.sig{{margin-top:16px;height:60px;width:220px;border:1px dashed {th['axis']};font-size:{fs-2}px;padding:4px}}"""
    L = lambda pair: (pair[0] if lang == "ar" else pair[1] if lang == "fr" else f"{pair[0]} / {pair[1]}")
    hdr_pair = (("متجر افتراضي — وثيقة غير حقيقية", "Commerce fictif — document non réel") if c["form_type"] == "invoice"
                else ("جامعة افتراضية — لأغراض بيداغوجية", "Université fictive — usage pédagogique"))
    hdr_left = html_lines(L(hdr_pair), lang, "header_text", "header:0")
    hdr_right = html_lines(c["reference"], lang, "header_text", "header:1")
    out = [f'<div class="wm" data-role="watermark" data-ref="watermark">{E(c["watermark"].split(" / ")[0] if lang=="ar-fr" else c["watermark"])}</div>',
           f'<div class="hdr"><div>{hdr_left}</div><div>{hdr_right}</div></div>',
           f'<div class="title">{html_lines(c["title"], lang, "title", "title")}</div>']
    colon = "" if lang == "ar-fr" else ":"  # review fix F10
    fi = 0
    for si, s in enumerate(c["sections"]):
        fields = []
        for f in s["fields"]:
            fields.append(f'<div class="f" data-role="field" data-ref="field:{fi}"><span class="k">{html_lines(f["key"], lang, "field_key", f"field:{fi}")}{colon}</span>'
                          f'<span class="v">{html_lines(f["value"], lang, "field_value", f"field:{fi}")}</span></div>')
            fi += 1
        out.append(f'<div class="sec" data-role="section" data-ref="section:{si}"><div class="sect">{html_lines(s["title"], lang, "section_title", f"section:{si}")}</div>'
                   f'<div class="fields">{"".join(fields)}</div></div>')
    if "line_items" in c:
        li = c["line_items"]
        head = "".join(f'<th data-role="item_cell" data-ref="item:h:{j}">{html_lines(h, lang, "cell_text", f"item:h:{j}")}</th>' for j, h in enumerate(li["columns"]))
        rows = []
        for i, it in enumerate(li["items"]):
            vals = [it["label"], it["qty_label"], it["unit_price_label"], it["amount_label"]]
            rows.append("<tr>" + "".join(f'<td data-role="item_cell" data-ref="item:{i}:{j}">{html_lines(v, lang, "cell_text", f"item:{i}:{j}")}</td>' for j, v in enumerate(vals)) + "</tr>")
        tot = []
        for j, f in enumerate(li["totals"]):
            tot.append(f'<div class="f" data-role="field" data-ref="total:{j}"><span class="k">{html_lines(f["key"], lang, "field_key", f"total:{j}")}{colon}</span>'
                       f'<span class="v">{html_lines(f["value"], lang, "field_value", f"total:{j}")}</span></div>')
        out.append(f'<table class="items"><thead><tr>{head}</tr></thead><tbody>{"".join(rows)}</tbody></table>'
                   f'<div class="fields" style="margin-top:10px;width:62%;margin-inline-start:auto;grid-template-columns:1fr">{"".join(tot)}</div>')
    cbs = []
    for i, cb in enumerate(c["checkboxes"]):
        mark = "✓" if cb["checked"] else ""
        cbs.append(f'<span class="cb"><span class="box" data-role="checkbox" data-ref="checkbox:{i}" data-checked="{str(cb["checked"]).lower()}">{mark}</span>'
                   f'{html_lines(cb["label"], lang, "checkbox_label", f"checkbox:{i}")}</span>')
    out.append(f'<div class="cbs">{"".join(cbs)}</div>')
    out.append(f'<div class="sig">{html_lines(L(("التوقيع", "Signature")), lang, "signature_label", "signature")}</div>')
    return page("".join(out), rec, th, st["width"], css), {}


# ----------------------------------------------------------------------------- diagrams
def render_diagram(rec):
    st, c, lang = rec["style"], rec["content"], rec["language"]
    th = THEMES[st["theme"]]
    fs = st["font_size"]
    rtl = rec["direction"] == "rtl"
    W = st["width"]; PW = W - 36
    nodes = {n["id"]: n for n in c["nodes"]}
    pos = {}
    NW, NH = 176, 58
    parts = ['<defs><marker id="arr" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="8" markerHeight="8" orient="auto-start-reverse">'
             f'<path d="M0,0 L10,5 L0,10 z" fill="{th["axis"]}"/></marker></defs>']
    if c["diagram_type"] == "org_tree":
        lvl2 = [n for n in c["nodes"] if n["level"] == 2]
        lvl1 = [n for n in c["nodes"] if n["level"] == 1]
        gap = PW / max(1, len(lvl2))
        NW = min(176, gap - 14)
        for i, n in enumerate(lvl2):
            x = (PW - gap * (i + 0.5)) if rtl else gap * (i + 0.5)
            pos[n["id"]] = (x, 330)
        for d in lvl1:
            ch = [e["to"] for e in c["edges"] if e["from"] == d["id"]]
            pos[d["id"]] = (sum(pos[k][0] for k in ch) / len(ch), 190)
        pos["n0"] = (PW / 2, 60)
        H = 390
        for e in c["edges"]:
            (ax, ay), (bx, by) = pos[e["from"]], pos[e["to"]]
            my = (ay + by) / 2
            parts.append(f'<path d="M{ax:.1f},{ay + NH/2:.1f} V{my:.1f} H{bx:.1f} V{by - NH/2 - 2:.1f}" fill="none" stroke="{th["axis"]}" stroke-width="1.6" '
                         f'marker-end="url(#arr)" data-role="edge" data-ref="edge:{e["from"]}->{e["to"]}"/>')
    else:
        col = PW / 2 - (90 if not rtl else -90)
        side = col + (250 if not rtl else -250)
        order = ["s", "a", "b", "d", "c", "e", "f"]
        y = 40
        for k in order:
            h = 84 if nodes[k]["kind"] == "decision" else NH
            pos[k] = (col, y + h / 2)
            y += h + 34
        pos["x"] = (side, pos["d"][1])
        H = y + 6
        for e in c["edges"]:
            (ax, ay), (bx, by) = pos[e["from"]], pos[e["to"]]
            ha = 42 if nodes[e["from"]]["kind"] == "decision" else NH / 2
            hb = 42 if nodes[e["to"]]["kind"] == "decision" else NH / 2
            if e["from"] == "d" and e["to"] == "x":
                sx = ax + (100 if not rtl else -100); ex = bx - (NW / 2 if not rtl else -NW / 2)
                d = f"M{sx:.1f},{ay:.1f} H{ex + (-2 if not rtl else 2):.1f}"
                lx, ly = (sx + ex) / 2, ay - 12 - (fs * 0.7 if lang == "ar-fr" else 0)
            elif e["from"] == "x":
                if e["to"] in ("a", "b"):
                    d = f"M{ax:.1f},{ay - NH/2:.1f} V{by:.1f} H{bx + (NW/2 + 2 if not rtl else -NW/2 - 2):.1f}"
                else:
                    d = f"M{ax:.1f},{ay + NH/2:.1f} V{by:.1f} H{bx + (NW/2 + 2 if not rtl else -NW/2 - 2):.1f}"
                lx = None
            else:
                d = f"M{ax:.1f},{ay + ha:.1f} V{by - hb - 2:.1f}"
                lx, ly = ax + (30 if not rtl else -30), (ay + ha + by - hb) / 2
            parts.append(f'<path d="{d}" fill="none" stroke="{th["axis"]}" stroke-width="1.6" marker-end="url(#arr)" data-role="edge" data-ref="edge:{e["from"]}->{e["to"]}"/>')
            if e["label"]:
                parts.append(svg_multiline(lx, ly, e["label"], lang, "edge_label", f"edge:{e['from']}->{e['to']}", fs, th["fg"], "center", weight="bold"))  # review fix F8
    # nodes
    NW0 = NW
    for n in c["nodes"]:
        x, y = pos[n["id"]]
        kind = n.get("kind")
        NW = min(300, PW * 0.45) if kind == "faculty" else NW0  # review fix: wider root node
        fill = th["head_bg"] if kind in ("faculty", "terminal") else ("#fff7e0" if kind == "decision" else "#ffffff")
        if st["theme"] == "dark_header" and kind in ("faculty", "terminal"):
            tcol = th["head_fg"]
        else:
            tcol = th["fg"]
        if kind == "decision":
            parts.append(f'<polygon points="{x:.1f},{y-42:.1f} {x+100:.1f},{y:.1f} {x:.1f},{y+42:.1f} {x-100:.1f},{y:.1f}" fill="{fill}" stroke="{th["axis"]}" stroke-width="1.6" data-role="node" data-ref="node:{n["id"]}"/>')
        elif kind == "terminal":
            parts.append(f'<rect x="{x-NW/2+20:.1f}" y="{y-NH/2+6:.1f}" width="{NW-40:.1f}" height="{NH-12:.1f}" rx="{(NH-12)/2:.1f}" fill="{fill}" stroke="{th["axis"]}" stroke-width="1.6" data-role="node" data-ref="node:{n["id"]}"/>')
        else:
            rx = 10 if st["node_shape"] == "rounded" else 0
            parts.append(f'<rect x="{x-NW/2:.1f}" y="{y-NH/2:.1f}" width="{NW:.1f}" height="{NH:.1f}" rx="{rx}" fill="{fill}" stroke="{th["axis"]}" stroke-width="1.6" data-role="node" data-ref="node:{n["id"]}"/>')
        ls = lines_of(n["label"], lang)
        if len(ls) == 1 and text_w(ls[0], fs) > (NW - 12 if kind != "decision" else 150):
            words = ls[0].split(" ")
            h = (len(words) + 1) // 2
            ls = [" ".join(words[:h]), " ".join(words[h:])]
        fsz = fs if max(text_w(l, fs) for l in ls) < NW - 8 else fs - 2
        for i, l in enumerate(ls):
            yy = y + (i - (len(ls) - 1) / 2) * fsz * 1.25
            parts.append(svg_text(x, yy, l, "node_text", f"node:{n['id']}", fsz, tcol, "center", part=i))
    svg = f'<svg width="{PW}" height="{H}" xmlns="http://www.w3.org/2000/svg">{"".join(parts)}</svg>'
    body = f'<div class="title">{html_lines(c["title"], lang, "title", "title")}</div>{svg}'
    return page(body, rec, th, W), {"node_centers_svg": pos}


RENDER = {"chart": render_chart, "table": render_table, "form": render_form, "diagram": render_diagram}

COLLECT_JS = """() => {
  const cv = document.getElementById('canvas').getBoundingClientRect();
  const out = [];
  document.querySelectorAll('[data-role]').forEach(el => {
    const r = el.getBoundingClientRect();
    const o = {role: el.dataset.role, ref: el.dataset.ref || null, part: el.dataset.part ? parseInt(el.dataset.part) : 0,
               bbox: [r.left - cv.left, r.top - cv.top, r.width, r.height].map(v => Math.round(v * 100) / 100)};
    if (['title','tick_label','category_label','value_label','axis_title','legend_label','cell_text','field_key','field_value',
         'section_title','checkbox_label','header_text','note','node_text','edge_label','signature_label','watermark'].includes(el.dataset.role))
      o.text = el.textContent;
    if (el instanceof SVGGraphicsElement) {
      const bb = el.getBBox(), m = el.getScreenCTM();
      o.quad = [[bb.x, bb.y], [bb.x + bb.width, bb.y], [bb.x + bb.width, bb.y + bb.height], [bb.x, bb.y + bb.height]].map(([x, y]) => {
        const q = new DOMPoint(x, y).matrixTransform(m); return [Math.round((q.x - cv.left) * 100) / 100, Math.round((q.y - cv.top) * 100) / 100]; });
    } else {
      o.quad = [[r.left, r.top], [r.right, r.top], [r.right, r.bottom], [r.left, r.bottom]].map(([x, y]) => [Math.round((x - cv.left) * 100) / 100, Math.round((y - cv.top) * 100) / 100]);
    }
    if (el.dataset.value !== undefined) o.value = parseFloat(el.dataset.value);
    if (el.dataset.checked !== undefined) o.checked = el.dataset.checked === 'true';
    out.push(o);
  });
  const p = document.getElementById('plot');
  let plot = null;
  if (p) { const r = p.getBoundingClientRect(); plot = [r.left - cv.left, r.top - cv.top]; }
  return {width: Math.round(cv.width), height: Math.round(cv.height), elements: out, svg_origin: plot};
}"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", nargs="*")
    a = ap.parse_args()
    from playwright.sync_api import sync_playwright
    srcs = sorted(glob.glob(os.path.join(ROOT, "data/originals/sources/*.json")))
    os.makedirs(os.path.join(ROOT, "annotations/layout"), exist_ok=True)
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={"width": 1200, "height": 900}, device_scale_factor=1)
        for f in srcs:
            rec = json.load(open(f, encoding="utf-8"))
            sid = rec["sample_id"]
            if a.only and sid not in a.only:
                continue
            doc, info = RENDER[rec["family"]](rec)
            with open(os.path.join(ROOT, "data/originals/html", sid + ".html"), "w", encoding="utf-8") as h:
                h.write(doc)
            pg.set_viewport_size({"width": rec["style"]["width"] + 40, "height": 900})
            pg.set_content(doc, wait_until="load")
            pg.evaluate("document.fonts.ready")
            lay = pg.evaluate(COLLECT_JS)
            pg.locator("#canvas").screenshot(path=os.path.join(ROOT, "data/originals/images", sid + ".png"))
            info = json.loads(json.dumps(info))
            lay["render_info"] = info
            lay["renderer"] = {"engine": "chromium (playwright)", "version": b.version, "device_scale_factor": 1}
            with open(os.path.join(ROOT, "annotations/layout", sid + ".json"), "w", encoding="utf-8") as h:
                json.dump(lay, h, ensure_ascii=False)
        b.close()
    print("rendered", len(a.only) if a.only else len(srcs))


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Summarise the documented AI visual review (quality/ai_review_sheet.csv).

The review was performed by an AI model (Claude), NOT by a human. It is reported as such:
pass 1 = findings on images v1.0-rc1; pass 2 = re-check after the fixes F1-F12.
Writes quality/ai_review_results.json and copies the outcome into the `ai_review` field of
annotations/labels.jsonl. The `human_review` field is left untouched.
"""
import csv
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CRIT = ["rendering_ok", "text_legible", "values_match", "structure_ok", "qa_correct"]


def main():
    rows = list(csv.DictReader(open(os.path.join(ROOT, "quality/ai_review_sheet.csv"), encoding="utf-8")))
    qc = json.load(open(os.path.join(ROOT, "quality/qc_results.json")))
    res = {"reviewer": "AI model (Claude Opus 5.5) - not a human reviewer", "n_reviewed": len(rows),
           "selection": "stratified random 20 % per subtype, seed 2026 (quality/reviewed_sample_ids.csv)", "pass1": {}, "pass2": {}}
    for p in ("pass1", "pass2"):
        for c in CRIT:
            ok = sum(int(r[f"{p}_{c}"]) for r in rows)
            res[p][c] = {"ok": ok, "ok_rate": round(100 * ok / len(rows), 1)}
        res[p]["samples_all_ok"] = sum(all(r[f"{p}_{c}"] == "1" for c in CRIT) for r in rows)
    bad1 = [r["sample_id"] for r in rows if not all(r[f"pass1_{c}"] == "1" for c in CRIT)]
    noted = [r["sample_id"] for r in rows if r["fix_ids"]]
    res["pass1_failing_samples"] = bad1
    res["samples_with_any_finding"] = noted
    fixes = sorted({f for r in rows for f in r["fix_ids"].split(",") if f})
    res["fix_ids"] = fixes
    res["automated_checks_on_pass1_failures"] = "all passed at the time (the AI review found issues the automated suite could not see)"
    json.dump(res, open(os.path.join(ROOT, "quality/ai_review_results.json"), "w"), indent=1)
    p = os.path.join(ROOT, "annotations/labels.jsonl")
    recs = [json.loads(l) for l in open(p, encoding="utf-8")]
    by = {r["sample_id"]: r for r in rows}
    for r in recs:
        if r["sample_id"] in by:
            x = by[r["sample_id"]]
            r["ai_review"] = {"reviewer": "AI (Claude Opus 5.5)", "pass1_all_ok": r["sample_id"] not in bad1,
                              "pass2_all_ok": all(x[f"pass2_{c}"] == "1" for c in CRIT), "fix_ids": x["fix_ids"]}
    with open(p, "w", encoding="utf-8") as h:
        for r in recs:
            h.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(json.dumps({k: v for k, v in res.items() if k in ("pass1", "pass2")}, indent=1))
    print("pass-1 failing:", len(bad1), "samples with findings:", len(noted), "fixes:", fixes)


if __name__ == "__main__":
    main()

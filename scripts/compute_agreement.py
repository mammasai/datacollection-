#!/usr/bin/env python3
"""Compute inter-reviewer agreement from the completed quality/reviewed_sample_ids.csv.

For each criterion: percent agreement, Cohen's kappa, prevalence of 'OK', and the list of
disagreements. Writes quality/human_audit_results.json and copies each sample's review
outcome into the `human_review` field of annotations/labels.jsonl. Refuses to run on an
incomplete sheet, so no placeholder numbers can reach the report.

Usage: python scripts/compute_agreement.py
"""
import csv
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CRIT = ["rendering_ok", "text_legible", "values_match", "structure_ok", "qa_correct"]


def kappa(a, b):
    n = len(a)
    po = sum(x == y for x, y in zip(a, b)) / n
    cats = sorted(set(a) | set(b))
    pe = sum((a.count(c) / n) * (b.count(c) / n) for c in cats)
    return po, (1.0 if pe == 1 else (po - pe) / (1 - pe))


def main():
    rows = list(csv.DictReader(open(os.path.join(ROOT, "quality/reviewed_sample_ids.csv"), encoding="utf-8")))
    missing = [r["sample_id"] for r in rows for c in CRIT for k in ("R1_", "R2_") if r[k + c].strip() not in ("0", "1")]
    if missing:
        print(f"Sheet incomplete: {len(set(missing))} sample(s) still lack 0/1 answers, e.g. {sorted(set(missing))[:5]}")
        sys.exit(1)
    res = {"n_reviewed": len(rows), "criteria": {}}
    for c in CRIT:
        a = [int(r["R1_" + c]) for r in rows]; b = [int(r["R2_" + c]) for r in rows]
        po, k = kappa(a, b)
        res["criteria"][c] = {"percent_agreement": round(100 * po, 1), "cohen_kappa": round(k, 3),
                              "R1_ok_rate": round(100 * sum(a) / len(a), 1), "R2_ok_rate": round(100 * sum(b) / len(b), 1),
                              "disagreements": [r["sample_id"] for r, x, y in zip(rows, a, b) if x != y]}
    final = {}
    for r in rows:
        ok = all(r["R1_" + c] == "1" and r["R2_" + c] == "1" for c in CRIT)
        final[r["sample_id"]] = {"both_reviewers_ok": ok, "resolution": r.get("resolution", ""), "resolved_by": r.get("resolved_by", "")}
    res["samples_flagged_by_any_reviewer"] = [s for s, v in final.items() if not v["both_reviewers_ok"]]
    unresolved = [s for s in res["samples_flagged_by_any_reviewer"] if not final[s]["resolution"].strip()]
    res["unresolved_flags"] = unresolved
    json.dump(res, open(os.path.join(ROOT, "quality/human_audit_results.json"), "w"), indent=1)
    p = os.path.join(ROOT, "annotations/labels.jsonl")
    recs = [json.loads(l) for l in open(p, encoding="utf-8")]
    for r in recs:
        if r["sample_id"] in final:
            r["human_review"] = final[r["sample_id"]]
            if not final[r["sample_id"]]["both_reviewers_ok"] and "human_flagged" not in r["quality_flags"]:
                r["quality_flags"].append("human_flagged")
    with open(p, "w", encoding="utf-8") as h:
        for r in recs:
            h.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(json.dumps({k: {kk: vv for kk, vv in v.items() if kk != "disagreements"} for k, v in res["criteria"].items()}, indent=1))
    print("flagged:", len(res["samples_flagged_by_any_reviewer"]), "unresolved:", len(unresolved))
    if unresolved:
        print("Write a resolution (and an anonymised resolver code) for every flagged sample before freezing v1.0.")


if __name__ == "__main__":
    main()

#!/usr/bin/env bash
# Rebuild DZ-I2S from scratch and re-run every check. Deterministic (seed 2026).
# Requirements: Python 3.10+, playwright + chromium, Pillow, numpy, jsonschema, matplotlib, tesseract (ara, fra).
set -euo pipefail
cd "$(dirname "$0")"
python3 scripts/generate_sources.py --out data/originals/sources --seed 2026   # gold structured data
python3 scripts/render.py                                                     # HTML/SVG -> PNG + DOM boxes
python3 scripts/build_labels.py                                               # labels.jsonl + manifest.csv
python3 scripts/make_derived.py --fraction 0.2 --seed 2026                    # degraded derived subset
python3 scripts/make_simulated_captures.py --seed 2026                        # simulated phone captures (not real photos)
python3 scripts/qc_checks.py                                                  # automated verification
python3 scripts/deduplicate.py
python3 scripts/make_review_sheet.py                                          # keeps an existing filled sheet
python3 scripts/ocr_audit.py --workers 2                                      # independent OCR legibility audit
python3 scripts/ocr_condition_study.py --workers 2                            # same text, three acquisition conditions
python3 scripts/ai_review_summary.py                                          # summary of the documented AI visual review
if [ -s metadata/capture_log.csv ] && [ "$(wc -l < metadata/capture_log.csv)" -gt 1 ]; then
  python3 scripts/register_captures.py
fi
python3 scripts/compute_agreement.py || echo "human audit sheet not complete yet"
python3 scripts/dataset_stats.py
python3 scripts/make_qc_report.py
python3 scripts/validate.py --write-checksums
python3 scripts/validate.py

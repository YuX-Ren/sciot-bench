#!/usr/bin/env python3
"""Analyze 96-well plate reader CSV (8x12 matrix, A1..H12) from cal_c1_c3, cal_p1, or cal_p7."""

from __future__ import annotations

import argparse
import csv
import json
import math
from pathlib import Path
from typing import Dict, List


def load_plate_csv(path: Path) -> Dict[str, float]:
    rows = [r for r in csv.reader(path.read_text(encoding="utf-8").splitlines()) if any(c.strip() for c in r)]
    # Accept either raw 8x12 numeric grid or labeled row/column headers
    if len(rows) >= 9 and rows[1][0].strip().upper() in tuple("ABCDEFGH"):
        rows = [r[1:13] for r in rows[1:9]]
    else:
        rows = [r[:12] for r in rows[:8]]
    wells: Dict[str, float] = {}
    for r_idx, letter in enumerate("ABCDEFGH"):
        for c_idx in range(12):
            wells[f"{letter}{c_idx + 1}"] = float(rows[r_idx][c_idx])
    return wells


def mean_std(vals: List[float]):
    m = sum(vals) / len(vals)
    s = math.sqrt(sum((x - m) ** 2 for x in vals) / max(1, len(vals) - 1))
    return m, s


def analyze_c1_c3(wells: Dict[str, float]) -> dict:
    blk_m, blk_s = mean_std([wells[f"{r}12"] for r in "ABCD"])
    lod = blk_m + 3.0 * max(blk_s, 0.002)
    z_offsets = [-1.0, -2.0, -3.0, -4.0, -5.0, -6.0]
    tiers = [("90uL", "AB"), ("180uL", "CD"), ("250uL", "EF"), ("300uL", "GH")]
    grid = {}
    safe_z_all_fills = []
    for z_idx, z_mm in enumerate(z_offsets, start=1):
        contaminated = False
        per_fill = {}
        for label, letters in tiers:
            vals = [wells[f"{r}{z_idx}"] for r in letters]
            m, _ = mean_std(vals)
            hit = m > lod
            contaminated = contaminated or hit
            per_fill[label] = {"mean_au": round(m, 4), "carryover_detected": hit}
        grid[f"{z_mm}mm"] = per_fill
        if not contaminated:
            safe_z_all_fills.append(z_mm)
    return {
        "protocol": "cal_c1_c3_dye_carryover",
        "blank_mean_au": round(blk_m, 4),
        "lod_au": round(lod, 4),
        "safe_top_offsets_mm_across_all_fills": safe_z_all_fills,
        "recommended_tracker_z_threshold_mm": min(safe_z_all_fills) if safe_z_all_fills else -1.0,
        "grid": grid,
    }


def analyze_p7(wells: Dict[str, float]) -> dict:
    blk_m, _ = mean_std([wells[f"G{c}"] for c in range(1, 9)])
    tiers = [("A", 5.0), ("B", 10.0), ("C", 15.0), ("D", 20.0), ("E", 30.0), ("F", 50.0)]
    ref_slope = (mean_std([wells[f"F{c}"] - blk_m for c in range(1, 9)])[0]) / 50.0
    report = {}
    for letter, vol in tiers:
        net = [wells[f"{letter}{c}"] - blk_m for c in range(1, 9)]
        m, s = mean_std(net)
        cv_pct = 100.0 * s / max(1e-6, m)
        est_vol = m / max(1e-6, ref_slope)
        bias_pct = 100.0 * (est_vol - vol) / vol
        report[f"{vol}uL"] = {"cv_pct": round(cv_pct, 2), "bias_pct": round(bias_pct, 2), "passes_iso_5pct": cv_pct <= 5.0 and abs(bias_pct) <= 5.0}
    return {"protocol": "cal_p7_sub_nominal_precision", "tiers": report}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("c1_c3", "p7"))
    parser.add_argument("csv_file", type=Path)
    args = parser.parse_args()
    wells = load_plate_csv(args.csv_file)
    out = analyze_c1_c3(wells) if args.mode == "c1_c3" else analyze_p7(wells)
    print(json.dumps(out, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

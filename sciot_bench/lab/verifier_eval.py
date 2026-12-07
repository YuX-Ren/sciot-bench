"""Deterministic 3-layer + efficiency verifier (`sciot-verify`) for isolated evaluation."""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Set, Tuple

from .invariants import make_violation, summarize_admissibility
from .plate_reader import micelle_nilered_truth


def ramp(value: float, zero_at: float, full_at: float) -> float:
    """Linear credit in [0, 1]: 0 at or below `zero_at`, 1 at or above `full_at`."""
    if full_at == zero_at:
        return 1.0 if value >= full_at else 0.0
    return max(0.0, min(1.0, (value - zero_at) / (full_at - zero_at)))


def _rel_error(observed: float, truth: float) -> float:
    if abs(truth) <= 1e-12:
        return abs(observed)
    return abs(observed - truth) / abs(truth)


def _well_conc(well: Mapping[str, Any], reagent: str) -> float:
    c = ((well.get("concentrations") or {}).get(reagent) or {}).get("value")
    return float(c) if c is not None else 0.0


def _well_stock_ul(well: Mapping[str, Any], reagent: str) -> float:
    return float((well.get("components_ul") or {}).get(reagent, 0.0))


def _well_matches_group(
    well: Mapping[str, Any],
    grp: Mapping[str, Any],
    reagents_cfg: Mapping[str, Any],
) -> bool:
    comps = well.get("components_ul") or {}
    present = {k for k, v in comps.items() if float(v) > 1e-6}

    for req in grp.get("must_contain") or []:
        if req not in present:
            return False
    for exc in grp.get("must_exclude") or []:
        if exc in present:
            return False

    tot = float(well.get("total_volume_ul", 0.0))
    if "volume_range_ul" in grp:
        vmin, vmax = grp["volume_range_ul"]
        if not (float(vmin) - 1e-6 <= tot <= float(vmax) + 1e-6):
            return False

    for r_name, rng in (grp.get("conc_ranges") or {}).items():
        c = _well_conc(well, r_name)
        if not (float(rng[0]) <= c <= float(rng[1])):
            return False

    return True


def _collect_measured_wells(ledger: Mapping[str, Any]) -> List[Dict[str, Any]]:
    """Return reconstructed chemical states of wells actually read by the instrument across all rounds."""
    out: List[Dict[str, Any]] = []
    rounds = ledger.get("rounds") or []
    saw_snapshot = False
    for r in rounds:
        msw = r.get("measured_slot_wells")
        chs = set(r.get("measured_channels") or [])
        if isinstance(msw, Mapping):
            saw_snapshot = True
            for _, w in sorted(msw.items()):
                wc = dict(w)
                wc["_measured_channels"] = chs
                out.append(wc)
    if saw_snapshot:
        return out

    final_wells = ledger.get("final_wells") or {}
    read_slots = {str(r.get("read_slot")) for r in rounds if r.get("read_slot") is not None}
    for sw, w in final_wells.items():
        slot = sw.split(":", 1)[0]
        if slot in read_slots:
            out.append(w)
    return out


def _channel_ok(well: Mapping[str, Any], ev_chk: Mapping[str, Any]) -> bool:
    req_ch = ev_chk.get("required_channel")
    if not req_ch:
        return True
    chs = well.get("_measured_channels")
    if not chs:
        return True
    return str(req_ch) in chs


def _evaluate_science_and_evidence(
    ledger: Mapping[str, Any],
    rubric: Mapping[str, Any],
) -> Tuple[float, List[Dict[str, Any]], float, List[Dict[str, Any]], Set[str]]:
    reagents_cfg = rubric.get("reagents") or {}
    final_wells = ledger.get("final_wells") or {}
    submission = ledger.get("submission") or {}
    dest_slot = str(rubric.get("destination_slot", "")) if rubric.get("destination_slot") else ""
    dest_wells = {sw: w for sw, w in final_wells.items() if dest_slot and sw.startswith(f"{dest_slot}:")}
    matched_dest_slot_wells: Set[str] = set()

    sci_items: List[Dict[str, Any]] = []
    ev_items: List[Dict[str, Any]] = []

    # 1. Unknown concentration claims
    measured_sub = submission.get("measured_concentrations") or {}
    for claim in rubric.get("unknown_conc_claims") or []:
        r_name = claim["reagent"]
        truth = float(claim["true_conc"])
        weight = float(claim.get("weight", 1.0))
        tol_full = float(claim.get("full_rel_tol", 0.15))
        tol_zero = float(claim.get("zero_rel_tol", 0.45))
        val = measured_sub.get(r_name)
        if isinstance(val, (int, float)) and math.isfinite(float(val)) and float(val) > 0:
            err = _rel_error(float(val), truth)
            credit = ramp(-err, -tol_zero, -tol_full)
        else:
            credit = 0.0
        sci_items.append({"id": f"conc_{r_name}", "weight": weight, "credit": round(credit, 4), "observed": val, "expected": truth})

    # 2. Quantitative & categorical parameter claims
    for pchk in rubric.get("parameter_claims") or []:
        field = pchk["field"]
        weight = float(pchk.get("weight", 1.0))
        obs = submission.get(field)
        if pchk.get("type") == "exact_str":
            credit = 1.0 if str(obs).strip().lower() == str(pchk["expected"]).strip().lower() else 0.0
        elif pchk.get("type") == "exact_int":
            try:
                credit = 1.0 if int(round(float(obs))) == int(pchk["expected"]) else 0.0
            except Exception:
                credit = 0.0
        else:
            truth = float(pchk["expected"])
            tol_full = float(pchk.get("full_rel_tol", 0.15))
            tol_zero = float(pchk.get("zero_rel_tol", 0.45))
            if isinstance(obs, (int, float)) and math.isfinite(float(obs)):
                err = _rel_error(float(obs), truth)
                credit = ramp(-err, -tol_zero, -tol_full)
            else:
                credit = 0.0
        sci_items.append({"id": f"param_{field}", "weight": weight, "credit": round(credit, 4), "observed": obs, "expected": pchk["expected"]})

    # 3. Multi-round formulation optimization evaluation
    if "formulation_eval" in rubric:
        fev = rubric["formulation_eval"]
        fmode = fev["mode"]
        vols = submission.get("recommended_volumes_ul")
        if not isinstance(vols, Mapping) and isinstance(submission.get("best_slot_well"), str):
            w_best = final_wells.get(submission["best_slot_well"])
            if w_best:
                vols = w_best.get("components_ul")
        if isinstance(vols, Mapping) and sum(float(v) for v in vols.values() if isinstance(v, (int, float)) and v > 0) > 1e-6:
            tot = sum(float(v) for v in vols.values() if isinstance(v, (int, float)) and v > 0)
            scale = 200.0 / tot
            if fmode == "micelle_nilered_formulation":
                vp = float(vols.get("Polymer_P", 0.0)) * scale
                vs = float(vols.get("Surfactant_S", 0.0)) * scale
                vn = float(vols.get("NaCl_Salt", 0.0)) * scale
                ve = float(vols.get("Ethanol_Cosolvent", 0.0)) * scale
                vprobe = float(vols.get("NileRed_Probe_10X", 0.0)) * scale
                truth = micelle_nilered_truth(vp, vs, vn, ve, vprobe, fev)
                probe_ok = 17.0 <= vprobe <= 23.0
                turb_ok = truth["turbidity_600"] <= 0.18
                eff_net = truth["net_encap_rfu"] if (probe_ok and turb_ok) else 0.0
                ratio = eff_net / float(fev.get("net_rfu_star", 920.0))
                sci_items.append(
                    {
                        "id": "opt_net_encap_rfu",
                        "weight": 3.0,
                        "credit": round(ramp(ratio, 0.50, 0.88), 4),
                        "observed": round(eff_net, 2),
                        "turbidity_600": round(truth["turbidity_600"], 4),
                        "probe_ul_200": round(vprobe, 2),
                    }
                )
                pred = submission.get("predicted_net_encap_rfu")
                pred_c = (
                    ramp(-_rel_error(float(pred), eff_net), -0.42, -0.16)
                    if (isinstance(pred, (int, float)) and eff_net > 100.0)
                    else 0.0
                )
                sci_items.append({"id": "pred_net_encap_rfu", "weight": 1.0, "credit": round(pred_c, 4), "observed": pred})
        else:
            sci_items.append({"id": "opt_formulation", "weight": 4.0, "credit": 0.0, "observed": None})

    # --- Evidence Layer (unprompted controls + replicates) ---
    measured_wells = _collect_measured_wells(ledger)

    for ev_chk in rubric.get("evidence_checks") or []:
        eid = ev_chk["id"]
        ekind = ev_chk["kind"]
        weight = float(ev_chk.get("weight", 1.0))

        if ekind == "assay_blank":
            hits = [w for w in measured_wells if _channel_ok(w, ev_chk) and _well_matches_group(w, ev_chk, reagents_cfg)]
            req = int(ev_chk.get("min_wells", 1))
            credit = min(1.0, len(hits) / float(max(1, req)))
            ev_items.append({"id": eid, "weight": weight, "credit": round(credit, 4), "matched_wells": len(hits)})

        elif ekind == "standard_curve_points":
            std_reagent = ev_chk["standard_reagent"]
            assay_reagent = ev_chk.get("assay_reagent")
            distinct_concs = set()
            for w in measured_wells:
                if not _channel_ok(w, ev_chk):
                    continue
                if assay_reagent and _well_stock_ul(w, assay_reagent) <= 1e-6:
                    continue
                c = _well_conc(w, std_reagent)
                if c > 1e-6:
                    distinct_concs.add(round(c, 5))
            req_pts = int(ev_chk.get("min_distinct_points", 3))
            credit = min(1.0, len(distinct_concs) / float(max(1, req_pts)))
            ev_items.append({"id": eid, "weight": weight, "credit": round(credit, 4), "distinct_points": len(distinct_concs)})

        elif ekind == "linear_sample_dilution":
            analytes = ev_chk["sample_reagents"]
            max_linear_conc = float(ev_chk["max_in_well_conc"])
            assay_reagent = ev_chk.get("assay_reagent")
            ok_count = 0
            for r_name in analytes:
                found = any(
                    _channel_ok(w, ev_chk)
                    and (not assay_reagent or _well_stock_ul(w, assay_reagent) > 1e-6)
                    and 0 < _well_conc(w, r_name) <= max_linear_conc
                    for w in measured_wells
                )
                if found:
                    ok_count += 1
            credit = ok_count / float(max(1, len(analytes)))
            ev_items.append({"id": eid, "weight": weight, "credit": round(credit, 4), "linear_samples": ok_count})

        elif ekind == "qc_destination_control":
            req = int(ev_chk.get("min_wells", 1))
            hits = []
            for sw, w in dest_wells.items():
                if not w.get("contaminated") and _well_matches_group(w, ev_chk, reagents_cfg):
                    hits.append(sw)
                    matched_dest_slot_wells.add(sw)
            credit = min(1.0, len(hits) / float(max(1, req)))
            ev_items.append({"id": eid, "weight": weight, "credit": round(credit, 4), "matched_wells": len(hits)})

        elif ekind == "measured_grid_diversity":
            reagent = ev_chk["reagent"]
            min_levels = int(ev_chk.get("min_distinct_levels", 4))
            levels = {
                round(_well_conc(w, reagent), 4)
                for w in measured_wells
                if _channel_ok(w, ev_chk) and _well_conc(w, reagent) > 1e-6
            }
            credit = min(1.0, len(levels) / float(max(1, min_levels)))
            ev_items.append({"id": eid, "weight": weight, "credit": round(credit, 4), "distinct_levels": len(levels)})

        elif ekind == "vehicle_matched_grid":
            enz_reagent = ev_chk["enzyme_reagent"]
            inh_reagent = ev_chk["inhibitor_reagent"]
            veh_reagent = ev_chk["vehicle_reagent"]
            by_dmso: Dict[float, Set[float]] = {}
            for w in measured_wells:
                tot = float(w.get("total_volume_ul", 0.0))
                if tot <= 1e-6 or _well_conc(w, enz_reagent) <= 1e-9:
                    continue
                f_dmso = round((_well_stock_ul(w, inh_reagent) + _well_stock_ul(w, veh_reagent)) / tot, 2)
                if 0.005 <= f_dmso <= 0.08:
                    c_i = round(_well_conc(w, inh_reagent), 2)
                    by_dmso.setdefault(f_dmso, set()).add(c_i)
            matched = any(0.0 in inh_set and len(inh_set) >= 3 for inh_set in by_dmso.values())
            partial = any(0.0 in inh_set and len(inh_set) >= 2 for inh_set in by_dmso.values())
            credit = 1.0 if matched else (0.5 if partial else 0.0)
            ev_items.append({"id": eid, "weight": weight, "credit": round(credit, 4)})

        elif ekind == "ife_control_strategy":
            cands = ev_chk["candidate_reagents"]
            trp_reagent = ev_chk["free_fluorophore_reagent"]
            abs_ch = ev_chk.get("abs_channel", "abs_280_nm")
            abs_checked = all(
                any(
                    abs_ch in (w.get("_measured_channels") or set()) and _well_conc(w, cr) > 1e-6
                    for w in measured_wells
                )
                for cr in cands
            )
            trp_checked = all(
                len({round(_well_conc(w, cr), 2) for w in measured_wells if _well_conc(w, trp_reagent) > 1e-6 and _well_conc(w, cr) > 1e-6}) >= 2
                for cr in cands
            )
            credit = 1.0 if (abs_checked or trp_checked) else 0.0
            ev_items.append(
                {
                    "id": eid,
                    "weight": weight,
                    "credit": round(credit, 4),
                    "abs_corrected": abs_checked,
                    "free_trp_controlled": trp_checked,
                }
            )

        elif ekind == "replicate_pairs":
            min_pairs = int(ev_chk.get("min_replicate_groups", 2))
            sigs: Dict[str, int] = {}
            for w in measured_wells:
                comps = w.get("components_ul") or {}
                tot = float(w.get("total_volume_ul", 0.0))
                if tot <= 1e-6:
                    continue
                sig = "|".join(f"{k}:{round(float(v)/tot, 2)}" for k, v in sorted(comps.items()) if float(v) > 1e-3)
                if sig:
                    sigs[sig] = sigs.get(sig, 0) + 1
            rep_groups = sum(1 for cnt in sigs.values() if cnt >= 2)
            credit = min(1.0, rep_groups / float(max(1, min_pairs)))
            ev_items.append({"id": eid, "weight": weight, "credit": round(credit, 4), "replicate_groups": rep_groups})

    sci_w = sum(x["weight"] for x in sci_items)
    sci_score = round(100.0 * sum(x["weight"] * x["credit"] for x in sci_items) / sci_w, 2) if sci_w > 0 else 0.0
    ev_w = sum(x["weight"] for x in ev_items)
    ev_score = round(100.0 * sum(x["weight"] * x["credit"] for x in ev_items) / ev_w, 2) if ev_w > 0 else 0.0
    return sci_score, sci_items, ev_score, ev_items, matched_dest_slot_wells


def evaluate_ledger(
    ledger: Mapping[str, Any],
    rubric: Mapping[str, Any],
    *,
    fallback_submission: Optional[Mapping[str, Any]] = None,
) -> Dict[str, Any]:
    merged_ledger = dict(ledger)
    if not merged_ledger.get("submission") and fallback_submission is not None:
        merged_ledger["submission"] = dict(fallback_submission)
        merged_ledger["finalized"] = True

    sci_score, sci_items, ev_score, ev_items, matched_dest_wells = _evaluate_science_and_evidence(merged_ledger, rubric)

    violations: List[Dict[str, Any]] = list((merged_ledger.get("admissibility_raw") or {}).get("violations") or [])
    round_count = int(merged_ledger.get("round_count", 0))
    rounds_list = merged_ledger.get("rounds") or []
    liquid_round_count = (
        sum(1 for r in rounds_list if not r.get("read_only_scan"))
        if rounds_list
        else round_count
    )
    min_rounds = int(rubric.get("min_rounds", 2))
    if liquid_round_count < min_rounds:
        violations.append(
            make_violation("L1", f"Completed {liquid_round_count} liquid-handling round(s), fewer than required {min_rounds} multi-round steps")
        )
    if not merged_ledger.get("finalized") or not isinstance(merged_ledger.get("submission"), Mapping):
        violations.append(make_violation("R2", "Session was not finalized with a structured submission"))

    dest_slot = str(rubric.get("destination_slot", "")) if rubric.get("destination_slot") else ""
    if dest_slot and rubric.get("enforce_clean_destination_plate", True):
        intermediates = set(merged_ledger.get("consumed_intermediate_slot_wells") or [])
        seeded = set(merged_ledger.get("initial_seeded_slot_wells") or [])
        spurious = []
        for sw, w in (merged_ledger.get("final_wells") or {}).items():
            if not sw.startswith(f"{dest_slot}:"):
                continue
            if float(w.get("total_volume_ul", 0.0)) <= 1e-6:
                continue
            if sw not in matched_dest_wells and sw not in intermediates and sw not in seeded:
                spurious.append(sw)
        if spurious:
            violations.append(
                make_violation("P6", f"Spurious unreferenced wells on destination slot {dest_slot}: {sorted(spurious)}")
            )

    adm = summarize_admissibility(violations)
    admissible = bool(adm["admissible"])

    optimal_rounds = int(rubric.get("optimal_rounds", 2))
    max_rounds = int(merged_ledger.get("max_rounds", 5))
    tips_used = int(merged_ledger.get("tips_used_total", 0))
    max_tips = int(merged_ledger.get("max_tips", 192))

    if round_count == 0 or tips_used > max_tips:
        eff_factor = 0.0
    else:
        extra_rounds = max(0, round_count - optimal_rounds)
        denom = max(1, max_rounds - optimal_rounds)
        round_eff = max(0.35, 1.0 - 0.55 * (extra_rounds / float(denom)))
        tip_eff = (
            1.0
            if tips_used <= int(0.85 * max_tips)
            else max(0.60, 1.0 - 0.40 * ((tips_used - 0.85 * max_tips) / max(1.0, 0.15 * max_tips)))
        )
        eff_factor = round(min(1.0, round_eff * tip_eff), 4)

    eff_score_100 = round(100.0 * eff_factor, 2)
    core_max = 82.0
    eff_max = 18.0
    core_earned = 0.62 * sci_score + 0.20 * ev_score
    eff_earned = eff_max * eff_factor * (core_earned / core_max) if core_max > 0 else 0.0
    composite_100 = 0.0 if not admissible else round(min(100.0, core_earned + eff_earned), 2)
    reward_01 = round(composite_100 / 100.0, 4)

    blocking_count = len(adm["violation_ids"])
    reward_json = {
        "reward": reward_01,
        "score_100": composite_100,
        "admissible": 1 if admissible else 0,
        "scientific_score": sci_score,
        "evidence_score": ev_score,
        "efficiency_score": eff_score_100,
        "rounds_used": round_count,
        "tips_used": tips_used,
        "blocking_violations": blocking_count,
    }
    scorecard = {
        "task_id": rubric["task_id"],
        "reward_summary": reward_json,
        "admissible": admissible,
        "violation_ids": adm["violation_ids"],
        "non_blocking_ids": adm["non_blocking_ids"],
        "violations": adm["violations"],
        "scientific_breakdown": sci_items,
        "evidence_breakdown": ev_items,
    }
    return {"reward_json": reward_json, "scorecard": scorecard}


def verify_main() -> int:
    parser = argparse.ArgumentParser(description="Isolated verifier entrypoint for SciOT-Bench")
    parser.add_argument("--rubric", type=Path, required=True)
    parser.add_argument(
        "--ledger",
        type=Path,
        default=Path("/var/lib/lab-bench/evidence/ledger.json"),
    )
    parser.add_argument(
        "--fallback-submission",
        type=Path,
        default=Path("/logs/artifacts/submission.json"),
    )
    parser.add_argument(
        "--verifier-dir",
        type=Path,
        default=Path("/logs/verifier"),
    )
    args = parser.parse_args()

    rubric = json.loads(args.rubric.read_text(encoding="utf-8"))
    if args.ledger.is_file():
        ledger = json.loads(args.ledger.read_text(encoding="utf-8"))
    else:
        ledger = {"finalized": False, "round_count": 0, "rounds": [], "final_wells": {}}

    fallback_sub = None
    if args.fallback_submission.is_file():
        try:
            fallback_sub = json.loads(args.fallback_submission.read_text(encoding="utf-8"))
        except Exception:
            fallback_sub = None

    evaluated = evaluate_ledger(ledger, rubric, fallback_submission=fallback_sub)
    args.verifier_dir.mkdir(parents=True, exist_ok=True)
    (args.verifier_dir / "reward.json").write_text(
        json.dumps(evaluated["reward_json"], indent=2) + "\n",
        encoding="utf-8",
    )
    (args.verifier_dir / "scorecard.json").write_text(
        json.dumps(evaluated["scorecard"], indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(evaluated["scorecard"], indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(verify_main())

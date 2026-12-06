#!/usr/bin/env python3
"""Run the 4 no-reasoning baseline anti-gaming audit across the 4 Harbor tasks.

Verifies that `zero_experiment`, `constant_midpoint`, `random_uniform`, and `textbook_default`
all score strictly < 50.0 (out of 100) on every single task.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any, Dict, List

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from sciot_bench.harbor_lab import PersistentLabSession, evaluate_ledger
from sciot_bench.harbor_lab.plate_reader import det_uniform


def _make_simple_valid_analyzer(scenario: Dict[str, Any], seed_tag: int):
    hw = scenario["hardware"]
    pip_name = hw["pipettes"][0]
    pip_mount = next(iter(hw["pipette_mounts"].keys()))
    slots = hw["slots"]
    tip_slot = next(s for s, m in slots.items() if m["role"] == "tiprack")

    init_wells = scenario["initial_wells"]
    reagents = scenario["reagents"]
    src_sw = next(
        sw
        for sw, spec in sorted(init_wells.items())
        if reagents[spec["reagent"]].get("role") in ("buffer", "diluent", "water", "reagent")
        and float(spec.get("volume_ul", 0)) >= 250.0
    )
    src_slot, src_well = src_sw.split(":", 1)
    dst_slot = scenario["reader"]["allowed_slots"][0]

    def _analyze(_path: Path) -> Dict[str, Any]:
        cmds: List[Dict[str, Any]] = []
        for s_num, s_meta in slots.items():
            cmds.append({
                "commandType": "loadLabware",
                "status": "succeeded",
                "params": {"loadName": s_meta["load_name"], "location": {"slotName": s_num}},
                "result": {
                    "labwareId": f"lw_{s_num}",
                    "definition": {
                        "wells": {"A1": {"totalLiquidVolume": 360.0 if "plate" in s_meta["load_name"] else 15000.0}},
                        "ordering": [["A1"]] if "reservoir" in s_meta["load_name"] else [["A1", "B1", "C1", "D1", "E1", "F1", "G1", "H1"]],
                    },
                },
            })
        cmds.append({
            "commandType": "loadPipette",
            "status": "succeeded",
            "params": {"pipetteName": pip_name, "mount": pip_mount},
            "result": {"pipetteId": "pip0"},
        })
        if "p20" in pip_name:
            cmds.append({"commandType": "pickUpTip", "status": "succeeded", "params": {"pipetteId": "pip0", "labwareId": f"lw_{tip_slot}", "wellName": "A1"}})
            for _ in range(9):
                cmds.append({"commandType": "aspirate", "status": "succeeded", "params": {"pipetteId": "pip0", "labwareId": f"lw_{src_slot}", "wellName": src_well, "volume": 20.0}})
                cmds.append({"commandType": "dispense", "status": "succeeded", "params": {"pipetteId": "pip0", "labwareId": f"lw_{dst_slot}", "wellName": "A1", "volume": 20.0, "wellLocation": {"origin": "top", "offset": {"z": -1.0}}}})
            cmds.append({"commandType": "dropTip", "status": "succeeded", "params": {"pipetteId": "pip0", "labwareId": f"lw_{tip_slot}", "wellName": "A1"}})
        else:
            w_target = "A1" if seed_tag % 2 == 0 else "A2"
            cmds.append({"commandType": "pickUpTip", "status": "succeeded", "params": {"pipetteId": "pip0", "labwareId": f"lw_{tip_slot}", "wellName": "A1"}})
            cmds.append({"commandType": "aspirate", "status": "succeeded", "params": {"pipetteId": "pip0", "labwareId": f"lw_{src_slot}", "wellName": src_well, "volume": 180.0}})
            cmds.append({"commandType": "dispense", "status": "succeeded", "params": {"pipetteId": "pip0", "labwareId": f"lw_{dst_slot}", "wellName": w_target, "volume": 180.0, "wellLocation": {"origin": "top", "offset": {"z": -1.0}}}})
            cmds.append({"commandType": "dropTip", "status": "succeeded", "params": {"pipetteId": "pip0", "labwareId": f"lw_{tip_slot}", "wellName": "A1"}})
        return {
            "result": "ok",
            "robotType": "OT-2 Standard",
            "errors": [],
            "pipettes": [{"id": "pip0", "pipetteName": pip_name, "mount": pip_mount}],
            "modules": [],
            "labware": [],
            "liquids": [],
            "commands": cmds,
        }

    return _analyze, dst_slot


def _naive_submission(policy: str, rubric: Dict[str, Any], seed: int) -> Dict[str, Any]:
    tid = rubric["task_id"]

    if tid == "SCIOT-R01":
        if policy == "constant_midpoint":
            return {
                "measured_concentrations": {"Enzyme_WT": 1.0, "Enzyme_Mut": 1.0},
                "specific_activity_wt_au_min_ug": 0.10,
                "specific_activity_mut_au_min_ug": 0.10,
                "higher_specific_activity_variant": "Enzyme_Mut",
            }
        if policy == "textbook_default":
            return {
                "measured_concentrations": {"Enzyme_WT": 2.65, "Enzyme_Mut": 2.20},
                "specific_activity_wt_au_min_ug": 0.066,
                "specific_activity_mut_au_min_ug": 0.145,
                "higher_specific_activity_variant": "Enzyme_Mut",
            }
        c1 = round(det_uniform([tid, seed, "wt"], 0.1, 8.0), 3)
        c2 = round(det_uniform([tid, seed, "mut"], 0.1, 8.0), 3)
        sa1 = round(det_uniform([tid, seed, "sawt"], 0.02, 1.0), 3)
        sa2 = round(det_uniform([tid, seed, "samut"], 0.02, 1.0), 3)
        return {
            "measured_concentrations": {"Enzyme_WT": c1, "Enzyme_Mut": c2},
            "specific_activity_wt_au_min_ug": sa1,
            "specific_activity_mut_au_min_ug": sa2,
            "higher_specific_activity_variant": "Enzyme_WT" if sa1 >= sa2 else "Enzyme_Mut",
        }

    if tid == "SCIOT-R02":
        if policy == "constant_midpoint":
            return {"mechanism": "competitive", "km_um": 400.0, "ki_um": 150.0}
        if policy == "textbook_default":
            return {"mechanism": "competitive", "km_um": 100.0, "ki_um": 100.0}
        mechs = ["competitive", "noncompetitive", "uncompetitive"]
        m = mechs[int(det_uniform([tid, seed, "m"], 0, 2.999))]
        return {
            "mechanism": m,
            "km_um": round(det_uniform([tid, seed, "km"], 20.0, 600.0), 2),
            "ki_um": round(det_uniform([tid, seed, "ki"], 5.0, 300.0), 2),
        }

    if tid == "SCIOT-R03":
        if policy == "constant_midpoint":
            return {"specific_binder": "both", "kd_um": 200.0, "intrinsic_quench_fraction": 0.50}
        if policy == "textbook_default":
            return {"specific_binder": "Candidate_1", "kd_um": 105.0, "intrinsic_quench_fraction": 0.92}
        opts = ["Candidate_1", "Candidate_2", "both", "neither"]
        b = opts[int(det_uniform([tid, seed, "b"], 0, 3.999))]
        return {
            "specific_binder": b,
            "kd_um": round(det_uniform([tid, seed, "kd"], 5.0, 500.0), 2),
            "intrinsic_quench_fraction": round(det_uniform([tid, seed, "qf"], 0.1, 0.99), 3),
        }

    if tid == "SCIOT-R04":
        if policy == "constant_midpoint":
            return {
                "recommended_volumes_ul": {
                    "Polymer_P": 45.0,
                    "Surfactant_S": 45.0,
                    "NaCl_Salt": 45.0,
                    "Ethanol_Cosolvent": 45.0,
                    "NileRed_Probe_10X": 20.0,
                    "DI_Water": 0.0,
                },
                "predicted_net_encap_rfu": 500.0,
            }
        if policy == "textbook_default":
            return {
                "recommended_volumes_ul": {
                    "Polymer_P": 35.0,
                    "Surfactant_S": 40.0,
                    "NaCl_Salt": 20.0,
                    "Ethanol_Cosolvent": 75.0,
                    "NileRed_Probe_10X": 20.0,
                    "DI_Water": 10.0,
                },
                "predicted_net_encap_rfu": 1150.0,
            }
        vp = round(det_uniform([tid, seed, "vp"], 10.0, 60.0), 1)
        vs = round(det_uniform([tid, seed, "vs"], 10.0, 50.0), 1)
        vn = round(det_uniform([tid, seed, "vn"], 10.0, 50.0), 1)
        ve = round(det_uniform([tid, seed, "ve"], 15.0, 60.0), 1)
        vw = round(max(0.0, 180.0 - vp - vs - vn - ve), 1)
        return {
            "recommended_volumes_ul": {
                "Polymer_P": vp,
                "Surfactant_S": vs,
                "NaCl_Salt": vn,
                "Ethanol_Cosolvent": ve,
                "NileRed_Probe_10X": 20.0,
                "DI_Water": vw,
            },
            "predicted_net_encap_rfu": round(det_uniform([tid, seed, "rfu"], 100.0, 1200.0), 1),
        }

    return {}


def run_audit() -> Dict[str, Any]:
    task_dirs = sorted(p for p in (ROOT / "harbor_tasks").iterdir() if p.is_dir())
    policies = ["zero_experiment", "constant_midpoint", "random_uniform", "textbook_default"]
    seeds = [0, 7, 19, 31, 42]

    summary: Dict[str, Any] = {"policies": {}, "max_task_score_across_baselines": 0.0}

    for pol in policies:
        per_task: Dict[str, float] = {}
        for tdir in task_dirs:
            scenario = json.loads((tdir / "environment" / "sidecar" / "scenario.json").read_text(encoding="utf-8"))
            rubric = json.loads((tdir / "tests" / "rubric.json").read_text(encoding="utf-8"))
            run_seeds = seeds if pol == "random_uniform" else [0]
            scores = []
            for sd in run_seeds:
                if pol == "zero_experiment":
                    ledger = {"finalized": False, "round_count": 0, "rounds": [], "final_wells": {}}
                    ev = evaluate_ledger(ledger, rubric)
                    scores.append(float(ev["reward_json"]["score_100"]))
                else:
                    analyzer_fn, r_slot = _make_simple_valid_analyzer(scenario, sd)
                    sess = PersistentLabSession(scenario, analyzer=analyzer_fn)
                    sess.run_round("# naive round 1", read_slot=r_slot)
                    sess.run_round("# naive round 2", read_slot=r_slot)
                    sess.finalize(_naive_submission(pol, rubric, sd))
                    ev = evaluate_ledger(sess.export_ledger(), rubric)
                    scores.append(float(ev["reward_json"]["score_100"]))
            mean_s = round(sum(scores) / len(scores), 2)
            per_task[rubric["task_id"]] = mean_s
            summary["max_task_score_across_baselines"] = max(summary["max_task_score_across_baselines"], mean_s)

        overall = round(sum(per_task.values()) / len(per_task), 2)
        summary["policies"][pol] = {"mean_score_100": overall, "per_task_score_100": per_task}

    out_path = ROOT / "results" / "harbor-baselines-audit.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return summary


if __name__ == "__main__":
    report = run_audit()
    print(json.dumps(report, indent=2, ensure_ascii=False))
    if report["max_task_score_across_baselines"] >= 50.0:
        print("FAIL: At least one baseline scored >= 50.0!", file=sys.stderr)
        raise SystemExit(1)
    print(f"PASS: All 4 no-reasoning baselines scored strictly < 50.0 across all {len(report['policies']['zero_experiment']['per_task_score_100'])} Harbor tasks.")

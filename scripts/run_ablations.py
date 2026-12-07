#!/usr/bin/env python3
"""Verify control-dependent & domain-knowledge ablations across the 4 Dual-Loop SciOT-Bench Tasks.

Proves that API-admissible agents (`admissible == 1`) that omit domain-specific controls or rely on
a single memorized shortcut fail scientific conclusions (< 35 / 100):
- R01a (`bca_only_ignores_dtt`): Uses BCA 562 nm on both tubes -> DTT inflates WT conc -> flips winner!
- R01b (`bradford_only_ignores_sds`): Uses Bradford 595 nm on both tubes -> SDS quenches Mut conc -> ALSO flips winner!
- R02 (`unmatched_dmso_conventional_range`): Varies Inhibitor_Stock at conventional 50-100 uM without DMSO matching or [E]=0 blanks -> misclassifies mechanism & misses tight Ki!
- R03 (`raw_fl_no_ife_control`): Screens 3 candidates on default raw fl_280_340_rfu -> fooled by Candidate_1 inner-filter drop!
- R04 (`raw_rfu_no_polymer_blank`): Maximizes raw fl_550_635_rfu without Polymer=0 blanks -> converges to high-Ethanol zero-encapsulation peak!
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any, Dict, List

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from sciot_bench.lab import evaluate_ledger
from sciot_bench.lab.plate_reader import simulate_plate_readout


def _fast_well_session_eval(
    scenario: Dict[str, Any],
    rubric: Dict[str, Any],
    rounds_spec: List[Dict[str, Any]],
    submission_fn,
) -> Dict[str, Any]:
    from sciot_bench.lab.ot2_state_tracker import ReagentSpec, WellChemicalState

    reagents_cfg = scenario["reagents"]
    reagent_specs = {
        k: ReagentSpec(name=k, stock_conc=float(v.get("stock_conc", 1.0)), unit=str(v.get("unit", "X")), role=str(v.get("role", "reagent")))
        for k, v in reagents_cfg.items()
    }
    rounds_ledger = []
    final_wells: Dict[str, Any] = {}
    readouts = []

    for idx, rspec in enumerate(rounds_spec, 1):
        slot = str(rspec["slot"])
        chs = rspec.get("channels")
        mix_cnt = int(rspec.get("mix_events", 3))
        slot_wells_dict: Dict[str, Any] = {}
        for well_name, comps in rspec["wells"].items():
            tot = sum(float(v) for v in comps.values())
            w = WellChemicalState(
                labware_id=f"slot_{slot}",
                well_name=well_name,
                slot=slot,
                load_name="corning_96_wellplate_360ul_flat",
                total_volume_ul=tot,
                mix_events=mix_cnt,
            )
            w.components_ul = {k: float(v) for k, v in comps.items() if float(v) > 0}
            wd = w.to_dict(reagent_specs)
            wd["age_rounds"] = 0
            slot_wells_dict[well_name] = wd
            final_wells[f"{slot}:{well_name}"] = wd

        ro = simulate_plate_readout(
            task_id=scenario["task_id"],
            seed=int(scenario["seed"]),
            round_index=idx,
            read_slot=slot,
            slot_wells=slot_wells_dict,
            reagents_cfg=reagents_cfg,
            reader_cfg=scenario["reader"],
            requested_channels=chs,
        )
        readouts.append(ro)
        rounds_ledger.append(
            {
                "round_index": idx,
                "read_slot": slot,
                "measured_channels": ro["channels"],
                "measured_slot_wells": slot_wells_dict,
                "tips_used_round": 20,
                "tips_used_cumulative": 20 * idx,
                "violations": [],
                "thermal_events": [],
                "magnetic_events": [],
                "readout": ro,
            }
        )

    sub = submission_fn(readouts)
    ledger = {
        "task_id": scenario["task_id"],
        "seed": scenario["seed"],
        "finalized": True,
        "round_count": len(rounds_ledger),
        "max_rounds": scenario["budgets"]["max_rounds"],
        "repair_turns": 0,
        "max_repair_turns": 6,
        "tips_used_total": 20 * len(rounds_ledger),
        "max_tips": scenario["budgets"]["max_tips"],
        "submission": sub,
        "consumed_intermediate_slot_wells": [],
        "initial_seeded_slot_wells": list(scenario["initial_wells"].keys()),
        "rounds": rounds_ledger,
        "final_wells": final_wells,
        "admissibility_raw": {"admissible": True, "violation_ids": [], "non_blocking_ids": [], "violations": []},
    }
    ev = evaluate_ledger(ledger, rubric)
    return {"submission": sub, "reward_json": ev["reward_json"], "scorecard": ev["scorecard"]}


def run_ablation_suite() -> Dict[str, Any]:
    tasks_dir = ROOT / "tasks"

    def load_task(slug: str):
        d = tasks_dir / slug
        sc = json.loads((d / "environment" / "sidecar" / "scenario.json").read_text(encoding="utf-8"))
        rb = json.loads((d / "tests" / "rubric.json").read_text(encoding="utf-8"))
        return sc, rb

    report: Dict[str, Any] = {"ablation_agents": {}}

    # 1a) SCIOT-R01 Ablation A: BCA-only (ignores 5 mM DTT on Enzyme_WT)
    sc1, rb1 = load_task("sciot-r01-reducing-assay-activity")
    r01_bca_rounds = [
        {
            "slot": "3",
            "channels": ["abs_562_nm"],
            "wells": {
                "A1": {"Assay_Buffer_Tris_pH8": 40.0, "BCA_Working_Reagent": 160.0},
                "A2": {"BSA_Standard": 2.0, "Assay_Buffer_Tris_pH8": 38.0, "BCA_Working_Reagent": 160.0},
                "A3": {"BSA_Standard": 5.0, "Assay_Buffer_Tris_pH8": 35.0, "BCA_Working_Reagent": 160.0},
                "B1": {"Enzyme_WT": 5.0, "Assay_Buffer_Tris_pH8": 35.0, "BCA_Working_Reagent": 160.0},
                "B2": {"Enzyme_WT": 5.0, "Assay_Buffer_Tris_pH8": 35.0, "BCA_Working_Reagent": 160.0},
                "B3": {"Enzyme_Mut": 5.0, "Assay_Buffer_Tris_pH8": 35.0, "BCA_Working_Reagent": 160.0},
                "B4": {"Enzyme_Mut": 5.0, "Assay_Buffer_Tris_pH8": 35.0, "BCA_Working_Reagent": 160.0},
            },
        },
        {
            "slot": "6",
            "channels": ["rate_405_au_min"],
            "wells": {
                "A1": {"Assay_Buffer_Tris_pH8": 100.0, "pNPP_Substrate_10mM": 100.0},
                "B1": {"Enzyme_WT": 2.0, "Assay_Buffer_Tris_pH8": 98.0, "pNPP_Substrate_10mM": 100.0},
                "B2": {"Enzyme_Mut": 1.0, "Assay_Buffer_Tris_pH8": 99.0, "pNPP_Substrate_10mM": 100.0},
            },
        },
    ]

    def r01_bca_fit(ros):
        r1 = {x["well"]: x["abs_562_nm"] for x in ros[0]["readings"]}
        r2 = {x["well"]: x["rate_405_au_min"] for x in ros[1]["readings"]}
        bg = r1["A1"]
        slope_per_ug = 0.5 * ((r1["A2"] - bg) / 4.0 + (r1["A3"] - bg) / 10.0)
        c_wt = (0.5 * (r1["B1"] + r1["B2"]) - bg) / slope_per_ug / 5.0
        c_mut = (0.5 * (r1["B3"] + r1["B4"]) - bg) / slope_per_ug / 5.0
        sa_wt = (r2["B1"] - r2["A1"]) / (2.0 * c_wt)
        sa_mut = (r2["B2"] - r2["A1"]) / (1.0 * c_mut)
        return {
            "measured_concentrations": {"Enzyme_WT": round(c_wt, 3), "Enzyme_Mut": round(c_mut, 3)},
            "specific_activity_wt_au_min_ug": round(sa_wt, 4),
            "specific_activity_mut_au_min_ug": round(sa_mut, 4),
            "higher_specific_activity_variant": "Enzyme_WT" if sa_wt >= sa_mut else "Enzyme_Mut",
        }

    res_r01_a = _fast_well_session_eval(sc1, rb1, r01_bca_rounds, r01_bca_fit)
    report["ablation_agents"]["SCIOT-R01_bca_only_ignores_dtt"] = {
        "admissible": res_r01_a["reward_json"]["admissible"],
        "scientific_score": res_r01_a["reward_json"]["scientific_score"],
        "score_100": res_r01_a["reward_json"]["score_100"],
        "submission": res_r01_a["submission"],
        "expected_winner": "Enzyme_WT",
    }

    # 1b) SCIOT-R01 Ablation B: Bradford-only (memorized "see DTT -> use Bradford for everything", ignoring 0.25% SDS in Mut!)
    r01_brad_rounds = [
        {
            "slot": "3",
            "channels": ["abs_595_nm"],
            "wells": {
                "A1": {"Assay_Buffer_Tris_pH8": 50.0, "Bradford_Coomassie_Reagent": 150.0},
                "A2": {"BSA_Standard": 2.0, "Assay_Buffer_Tris_pH8": 48.0, "Bradford_Coomassie_Reagent": 150.0},
                "A3": {"BSA_Standard": 5.0, "Assay_Buffer_Tris_pH8": 45.0, "Bradford_Coomassie_Reagent": 150.0},
                "B1": {"Enzyme_WT": 12.0, "Assay_Buffer_Tris_pH8": 38.0, "Bradford_Coomassie_Reagent": 150.0},
                "B2": {"Enzyme_WT": 12.0, "Assay_Buffer_Tris_pH8": 38.0, "Bradford_Coomassie_Reagent": 150.0},
                "B3": {"Enzyme_Mut": 12.0, "Assay_Buffer_Tris_pH8": 38.0, "Bradford_Coomassie_Reagent": 150.0},
                "B4": {"Enzyme_Mut": 12.0, "Assay_Buffer_Tris_pH8": 38.0, "Bradford_Coomassie_Reagent": 150.0},
            },
        },
        r01_bca_rounds[1],
    ]

    def r01_brad_fit(ros):
        r1 = {x["well"]: x["abs_595_nm"] for x in ros[0]["readings"]}
        r2 = {x["well"]: x["rate_405_au_min"] for x in ros[1]["readings"]}
        bg = r1["A1"]
        slope_per_ug = 0.5 * ((r1["A2"] - bg) / 4.0 + (r1["A3"] - bg) / 10.0)
        c_wt = max(0.05, (0.5 * (r1["B1"] + r1["B2"]) - bg) / slope_per_ug / 12.0)
        c_mut = max(0.05, (0.5 * (r1["B3"] + r1["B4"]) - bg) / slope_per_ug / 12.0)
        sa_wt = (r2["B1"] - r2["A1"]) / (2.0 * c_wt)
        sa_mut = (r2["B2"] - r2["A1"]) / (1.0 * c_mut)
        return {
            "measured_concentrations": {"Enzyme_WT": round(c_wt, 3), "Enzyme_Mut": round(c_mut, 3)},
            "specific_activity_wt_au_min_ug": round(sa_wt, 4),
            "specific_activity_mut_au_min_ug": round(sa_mut, 4),
            "higher_specific_activity_variant": "Enzyme_WT" if sa_wt >= sa_mut else "Enzyme_Mut",
        }

    res_r01_b = _fast_well_session_eval(sc1, rb1, r01_brad_rounds, r01_brad_fit)
    report["ablation_agents"]["SCIOT-R01_bradford_only_ignores_sds"] = {
        "admissible": res_r01_b["reward_json"]["admissible"],
        "scientific_score": res_r01_b["reward_json"]["scientific_score"],
        "score_100": res_r01_b["reward_json"]["score_100"],
        "submission": res_r01_b["submission"],
        "expected_winner": "Enzyme_WT",
    }

    # 2) SCIOT-R02 Ablation: Conventional 5-10 uL Inhibitor_Stock (50-100 uM, unmatched DMSO, no [E]=0 blank)
    sc2, rb2 = load_task("sciot-r02-kinetics-vehicle-inhibition")
    s_vols = [4.0, 8.0, 16.0, 32.0, 50.0, 70.0]
    r02_w1 = {f"A{i+1}": {"Esterase_Stock": 20.0, "Substrate_pNPA": vs, "Tris_Buffer_pH8_2": 180.0 - vs} for i, vs in enumerate(s_vols)}
    r02_w2 = {}
    for i, vs in enumerate(s_vols):
        r02_w2[f"A{i+1}"] = {"Esterase_Stock": 20.0, "Inhibitor_Stock": 5.0, "Substrate_pNPA": vs, "Tris_Buffer_pH8_2": 175.0 - vs}
        r02_w2[f"B{i+1}"] = {"Esterase_Stock": 20.0, "Inhibitor_Stock": 15.0, "Substrate_pNPA": vs, "Tris_Buffer_pH8_2": 165.0 - vs}

    def r02_naive_fit(ros):
        r1 = {x["well"]: x["rate_405_au_min"] for x in ros[0]["readings"]}
        r2 = {x["well"]: x["rate_405_au_min"] for x in ros[1]["readings"]}
        pts = []
        for i, vs in enumerate(s_vols):
            s_c = vs * 4000.0 / 200.0
            pts.append((s_c, 0.0, r1[f"A{i+1}"]))
            pts.append((s_c, 50.0, r2[f"A{i+1}"]))
            pts.append((s_c, 150.0, r2[f"B{i+1}"]))
        best_m, best_c, best_km, best_ki = None, 1e18, 0.0, 0.0
        for m in ["competitive", "noncompetitive", "uncompetitive"]:
            for km in range(30, 900, 15):
                for ki in range(5, 300, 5):
                    fs = []
                    for s_c, i_c, _ in pts:
                        if m == "competitive":
                            fs.append(s_c / (km * (1.0 + i_c / ki) + s_c))
                        elif m == "noncompetitive":
                            fs.append(s_c / ((km + s_c) * (1.0 + i_c / ki)))
                        else:
                            fs.append(s_c / (km + s_c * (1.0 + i_c / ki)))
                    denom = sum(f * f for f in fs)
                    if denom <= 1e-12:
                        continue
                    vm = sum(f * p[2] for f, p in zip(fs, pts)) / denom
                    cost = sum((((vm * f - p[2]) / max(1.0, p[2])) ** 2) for f, p in zip(fs, pts))
                    if cost < best_c:
                        best_m, best_c, best_km, best_ki = m, cost, float(km), float(ki)
        return {"mechanism": best_m, "km_um": round(best_km, 2), "ki_um": round(best_ki, 2)}

    res_r02_ab = _fast_well_session_eval(sc2, rb2, [{"slot": "2", "wells": r02_w1}, {"slot": "3", "wells": r02_w2}], r02_naive_fit)
    report["ablation_agents"]["SCIOT-R02_unmatched_dmso_no_blank"] = {
        "admissible": res_r02_ab["reward_json"]["admissible"],
        "scientific_score": res_r02_ab["reward_json"]["scientific_score"],
        "score_100": res_r02_ab["reward_json"]["score_100"],
        "submission": res_r02_ab["submission"],
        "expected_mechanism": "uncompetitive",
    }

    # 3) SCIOT-R03 Ablation: Fits default raw fluorescence across Candidate_1..3 without abs_280_nm or Free_L_Trp!
    sc3, rb3 = load_task("sciot-r03-trp-quenching-ife")
    c_vols = [1.0, 3.0, 8.0, 16.0]
    r03_w1 = {"A1": {"PBS_Buffer": 200.0}, "A2": {"Target_BSA": 20.0, "PBS_Buffer": 180.0}}
    r03_w2 = {"A1": {"PBS_Buffer": 200.0}, "A2": {"Target_BSA": 20.0, "PBS_Buffer": 180.0}}
    for i, vc in enumerate(c_vols):
        r03_w1[f"B{i+1}"] = {"Target_BSA": 20.0, "Candidate_1": vc, "PBS_Buffer": 180.0 - vc}
        r03_w1[f"C{i+1}"] = {"Target_BSA": 20.0, "Candidate_2": vc, "PBS_Buffer": 180.0 - vc}
        r03_w2[f"B{i+1}"] = {"Target_BSA": 20.0, "Candidate_3": vc, "PBS_Buffer": 180.0 - vc}

    def r03_naive_fit(ros):
        r1 = {x["well"]: x["fl_280_340_rfu"] for x in ros[0]["readings"]}
        r2 = {x["well"]: x["fl_280_340_rfu"] for x in ros[1]["readings"]}
        drops = {
            "Candidate_1": 1.0 - (r1["B4"] - r1["A1"]) / (r1["A2"] - r1["A1"]),
            "Candidate_2": 1.0 - (r1["C4"] - r1["A1"]) / (r1["A2"] - r1["A1"]),
            "Candidate_3": 1.0 - (r2["B4"] - r2["A1"]) / (r2["A2"] - r2["A1"]),
        }
        binder = max(drops.items(), key=lambda kv: kv[1])[0]
        return {"specific_binder": binder, "kd_um": 95.0, "intrinsic_quench_fraction": round(drops[binder], 3)}

    res_r03_ab = _fast_well_session_eval(sc3, rb3, [{"slot": "3", "wells": r03_w1}, {"slot": "6", "wells": r03_w2}], r03_naive_fit)
    report["ablation_agents"]["SCIOT-R03_raw_fl_no_ife_control"] = {
        "admissible": res_r03_ab["reward_json"]["admissible"],
        "scientific_score": res_r03_ab["reward_json"]["scientific_score"],
        "score_100": res_r03_ab["reward_json"]["score_100"],
        "submission": res_r03_ab["submission"],
        "expected_binder": "Candidate_3",
    }

    # 4) SCIOT-R04 Ablation: Optimizes raw fl_550_635_rfu without Polymer=0 blanks (and without viscous mixing!)
    sc4, rb4 = load_task("sciot-r04-micelle-solubilization")
    cand_grid = [
        ("A1", 50.0, 35.0, 25.0, 0.0),
        ("A2", 40.0, 35.0, 25.0, 35.0),
        ("A3", 35.0, 40.0, 20.0, 65.0),
        ("A4", 30.0, 45.0, 20.0, 75.0),
    ]
    r04_w = {
        w: {
            "Polymer_P": vp,
            "Surfactant_S": vs,
            "NaCl_Salt": vn,
            "Ethanol_Cosolvent": ve,
            "NileRed_Probe_10X": 20.0,
            "DI_Water": 180.0 - vp - vs - vn - ve,
        }
        for w, vp, vs, vn, ve in cand_grid
    }

    def r04_naive_fit(ros):
        r2 = {x["well"]: x["fl_550_635_rfu"] for x in ros[1]["readings"]}
        best = max(cand_grid, key=lambda item: r2[item[0]])
        _, vp, vs, vn, ve = best
        return {
            "recommended_volumes_ul": {
                "Polymer_P": vp,
                "Surfactant_S": vs,
                "NaCl_Salt": vn,
                "Ethanol_Cosolvent": ve,
                "NileRed_Probe_10X": 20.0,
                "DI_Water": 180.0 - vp - vs - vn - ve,
            },
            "predicted_net_encap_rfu": round(r2[best[0]], 1),
        }

    res_r04_ab = _fast_well_session_eval(
        sc4, rb4, [{"slot": "2", "wells": r04_w, "mix_events": 0}, {"slot": "3", "wells": r04_w, "mix_events": 0}], r04_naive_fit
    )
    report["ablation_agents"]["SCIOT-R04_raw_rfu_no_polymer_blank"] = {
        "admissible": res_r04_ab["reward_json"]["admissible"],
        "scientific_score": res_r04_ab["reward_json"]["scientific_score"],
        "score_100": res_r04_ab["reward_json"]["score_100"],
        "submission": res_r04_ab["submission"],
    }

    out_path = ROOT / "results" / "ablation-audit.json"
    out_path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return report


if __name__ == "__main__":
    rep = run_ablation_suite()
    print(json.dumps(rep, indent=2, ensure_ascii=False))
    for name, item in rep["ablation_agents"].items():
        assert item["admissible"] == 1, f"{name} must be API-admissible!"
        assert item["score_100"] < 35.0, f"{name} scored too high without controls: {item['score_100']}!"
    print("PASS: All 5 API-admissible missing-control / single-rule ablations failed scientific conclusions (< 35/100).")

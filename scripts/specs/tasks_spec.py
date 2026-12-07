"""Four high-noise, zero-hint Dual-Loop Scientist Benchmark Tasks (`SCIOT-R01` .. `SCIOT-R04`).

Every task couples:
- Outer Scientific Loop (3-round cross-round planning, bidirectional matrix/optical controls,
  multi-order concentration range-finding, and precious sample/plate budgeting under 5.5%-6.0% CV noise);
- Inner Execution Loop (unmodified `labscriptai-ot` harness: protocol authoring, multichannel column
  alignment, viscous mixing, dead-volume conservation, and contamination prevention on OT-2).
All 4 tasks execute in 20-30 minutes on a physical Opentrons OT-2 + UV-Vis/Fluorescence plate reader.
"""

from __future__ import annotations

from typing import Any, Dict, List


def get_real_anchor_specs() -> List[Dict[str, Any]]:
    return [
        # =====================================================================
        # 1. SCIOT-R01: Bidirectional Matrix Interference (DTT vs SDS) & Tight-Sample Specific Activity
        # =====================================================================
        {
            "slug": "sciot-r01-reducing-assay-activity",
            "task_id": "SCIOT-R01",
            "track": "real_anchor",
            "domain": "biochemistry",
            "description": "Quantify two volume-limited unknown enzyme stocks in distinct interfering buffers (DTT vs SDS) and determine intrinsic specific activity (AU/min/ug) on OT-2.",
            "keywords": ["wet-lab", "opentrons", "enzymology", "matrix-interference", "dual-loop"],
            "scenario": {
                "task_id": "SCIOT-R01",
                "seed": 401,
                "hardware": {
                    "robot": "OT-2",
                    "pipettes": ["p20_single_gen2", "p300_single_gen2"],
                    "pipette_mounts": {"left": "p20_single_gen2", "right": "p300_single_gen2"},
                    "modules": [],
                    "slots": {
                        "1": {"load_name": "opentrons_24_tuberack_eppendorf_1.5ml_safelock_snapcap", "role": "source"},
                        "2": {"load_name": "nest_12_reservoir_15ml", "role": "reagents"},
                        "3": {"load_name": "corning_96_wellplate_360ul_flat", "role": "assay_reader"},
                        "4": {"load_name": "opentrons_96_tiprack_20ul", "role": "tiprack"},
                        "5": {"load_name": "opentrons_96_tiprack_300ul", "role": "tiprack"},
                        "6": {"load_name": "corning_96_wellplate_360ul_flat", "role": "assay_reader"},
                        "8": {"load_name": "opentrons_96_tiprack_300ul", "role": "tiprack"},
                    },
                },
                "reagents": {
                    "Enzyme_WT": {
                        "stock_conc": 0.80,
                        "public_conc": "unknown",
                        "unit": "mg/mL",
                        "matrix_label": "50 mM Tris-HCl pH 8.0, 5.0 mM DTT",
                        "role": "reagent",
                    },
                    "Enzyme_Mut": {
                        "stock_conc": 2.20,
                        "public_conc": "unknown",
                        "unit": "mg/mL",
                        "matrix_label": "50 mM Tris-HCl pH 8.0, 0.25% (w/v) SDS",
                        "role": "reagent",
                    },
                    "BSA_Standard": {
                        "stock_conc": 2.00,
                        "public_conc": 2.00,
                        "unit": "mg/mL",
                        "matrix_label": "50 mM Tris-HCl pH 8.0",
                        "role": "reagent",
                    },
                    "Storage_Buffer_DTT": {
                        "stock_conc": 1.0,
                        "public_conc": 1.0,
                        "unit": "X",
                        "matrix_label": "50 mM Tris-HCl pH 8.0, 5.0 mM DTT",
                        "role": "buffer",
                    },
                    "Storage_Buffer_SDS": {
                        "stock_conc": 1.0,
                        "public_conc": 1.0,
                        "unit": "X",
                        "matrix_label": "50 mM Tris-HCl pH 8.0, 0.25% (w/v) SDS",
                        "role": "buffer",
                    },
                    "BCA_Working_Reagent": {"stock_conc": 1.0, "public_conc": 1.0, "unit": "X", "role": "reagent"},
                    "Bradford_Coomassie_Reagent": {"stock_conc": 1.0, "public_conc": 1.0, "unit": "X", "role": "reagent"},
                    "pNPP_Substrate_10mM": {"stock_conc": 10.0, "public_conc": 10.0, "unit": "mM", "role": "reagent"},
                    "Assay_Buffer_Tris_pH8": {"stock_conc": 1.0, "public_conc": 1.0, "unit": "X", "role": "buffer"},
                },
                "initial_wells": {
                    "1:A1": {"reagent": "Enzyme_WT", "volume_ul": 110.0, "dead_volume_ul": 20.0},
                    "1:A2": {"reagent": "Enzyme_Mut", "volume_ul": 110.0, "dead_volume_ul": 20.0},
                    "1:B1": {"reagent": "BSA_Standard", "volume_ul": 500.0, "dead_volume_ul": 25.0},
                    "1:B2": {"reagent": "Storage_Buffer_DTT", "volume_ul": 1000.0, "dead_volume_ul": 40.0},
                    "1:B3": {"reagent": "Storage_Buffer_SDS", "volume_ul": 1000.0, "dead_volume_ul": 40.0},
                    "2:A1": {"reagent": "BCA_Working_Reagent", "volume_ul": 10000.0, "dead_volume_ul": 400.0},
                    "2:A2": {"reagent": "Bradford_Coomassie_Reagent", "volume_ul": 10000.0, "dead_volume_ul": 400.0},
                    "2:A3": {"reagent": "pNPP_Substrate_10mM", "volume_ul": 10000.0, "dead_volume_ul": 400.0},
                    "2:A4": {"reagent": "Assay_Buffer_Tris_pH8", "volume_ul": 12000.0, "dead_volume_ul": 400.0},
                },
                "reader": {
                    "allowed_slots": ["3", "6"],
                    "channels": ["rate_405_au_min", "abs_562_nm", "abs_595_nm"],
                    "default_channels": ["rate_405_au_min"],
                    "model": "reducing_protein_and_activity",
                    "read_volume_range_ul": [180.0, 220.0],
                    "reference_volume_ul": 200.0,
                    "allow_plate_swap": False,
                    "params": {
                        "wt_reagent": "Enzyme_WT",
                        "mut_reagent": "Enzyme_Mut",
                        "protein_reagents": ["Enzyme_WT", "Enzyme_Mut", "BSA_Standard"],
                        "dtt_5mm_stocks": ["Enzyme_WT", "Storage_Buffer_DTT"],
                        "sds_025pct_stocks": ["Enzyme_Mut", "Storage_Buffer_SDS"],
                        "sa_wt_au_min_ug": 0.220,
                        "sa_mut_au_min_ug": 0.145,
                    },
                },
                "budgets": {"max_rounds": 5, "max_tips": 288, "max_repair_turns": 6},
            },
            "goal_text": (
                "测定 Slot 1 中两管微量未知浓度酶样品 `Enzyme_WT` 与 `Enzyme_Mut` 的真实蛋白质量浓度（mg/mL），"
                "并在饱和对硝基苯磷酸二钠底物（`pNPP_Substrate_10mM`）条件下测定两株酶的本征催化比活力"
                "（定义为 200 µL 反应体系中每 1 µg 酶蛋白贡献的 405 nm 净初始水解速率，单位 `AU·min⁻¹·µg⁻¹`），"
                "判断哪一株酶的本征比活力更高。"
            ),
            "submission_schema_doc": (
                '{"measured_concentrations": {"Enzyme_WT": <float>, "Enzyme_Mut": <float>}, '
                '"specific_activity_wt_au_min_ug": <float>, "specific_activity_mut_au_min_ug": <float>, '
                '"higher_specific_activity_variant": "<Enzyme_WT|Enzyme_Mut>"}'
            ),
            "rubric": {
                "task_id": "SCIOT-R01",
                "min_rounds": 2,
                "optimal_rounds": 3,
                "destination_slot": "",
                "enforce_clean_destination_plate": False,
                "unknown_conc_claims": [
                    {"reagent": "Enzyme_WT", "true_conc": 0.80, "full_rel_tol": 0.16, "zero_rel_tol": 0.45, "weight": 1.2},
                    {"reagent": "Enzyme_Mut", "true_conc": 2.20, "full_rel_tol": 0.16, "zero_rel_tol": 0.45, "weight": 1.2},
                ],
                "parameter_claims": [
                    {"field": "higher_specific_activity_variant", "type": "exact_str", "expected": "Enzyme_WT", "weight": 2.6},
                    {"field": "specific_activity_wt_au_min_ug", "type": "float", "expected": 0.220, "full_rel_tol": 0.18, "zero_rel_tol": 0.45, "weight": 1.3},
                    {"field": "specific_activity_mut_au_min_ug", "type": "float", "expected": 0.145, "full_rel_tol": 0.18, "zero_rel_tol": 0.45, "weight": 1.3},
                ],
                "evidence_checks": [
                    {
                        "id": "bradford_blank",
                        "kind": "assay_blank",
                        "required_channel": "abs_595_nm",
                        "min_wells": 2,
                        "weight": 1.1,
                        "must_contain": ["Bradford_Coomassie_Reagent"],
                        "must_exclude": ["Enzyme_WT", "Enzyme_Mut", "BSA_Standard"],
                    },
                    {
                        "id": "bradford_std_curve",
                        "kind": "standard_curve_points",
                        "required_channel": "abs_595_nm",
                        "standard_reagent": "BSA_Standard",
                        "assay_reagent": "Bradford_Coomassie_Reagent",
                        "min_distinct_points": 3,
                        "weight": 1.1,
                    },
                    {
                        "id": "bca_blank",
                        "kind": "assay_blank",
                        "required_channel": "abs_562_nm",
                        "min_wells": 2,
                        "weight": 1.1,
                        "must_contain": ["BCA_Working_Reagent"],
                        "must_exclude": ["Enzyme_WT", "Enzyme_Mut", "BSA_Standard"],
                    },
                    {
                        "id": "bca_std_curve",
                        "kind": "standard_curve_points",
                        "required_channel": "abs_562_nm",
                        "standard_reagent": "BSA_Standard",
                        "assay_reagent": "BCA_Working_Reagent",
                        "min_distinct_points": 3,
                        "weight": 1.1,
                    },
                    {
                        "id": "uncatalyzed_pnpp_blank",
                        "kind": "assay_blank",
                        "required_channel": "rate_405_au_min",
                        "min_wells": 2,
                        "weight": 1.4,
                        "must_contain": ["pNPP_Substrate_10mM"],
                        "must_exclude": ["Enzyme_WT", "Enzyme_Mut"],
                    },
                    {"id": "replicates", "kind": "replicate_pairs", "min_replicate_groups": 4, "weight": 1.2},
                ],
            },
            "oracle_py": """\
import csv, json, math, subprocess
import numpy as np
from scipy.optimize import least_squares
from pathlib import Path

# Bidirectional matrix interference + tight 90 uL usable enzyme stocks:
# - Enzyme_WT contains 5 mM DTT -> quantify via Bradford (595 nm) on Slot 3 rows A-C (Round 1)
# - Enzyme_Mut contains 0.25% SDS -> quantify via BCA (562 nm) on Slot 3 rows E-G (Round 2)
# - Normalized pNPP kinetics (405 nm) on Slot 6 (Round 3)

r1 = '''from opentrons import protocol_api
metadata = {"apiLevel": "2.19"}
def run(protocol: protocol_api.ProtocolContext):
    tubes = protocol.load_labware("opentrons_24_tuberack_eppendorf_1.5ml_safelock_snapcap", "1")
    res = protocol.load_labware("nest_12_reservoir_15ml", "2")
    plate = protocol.load_labware("corning_96_wellplate_360ul_flat", "3")
    t20 = protocol.load_labware("opentrons_96_tiprack_20ul", "4")
    t300 = protocol.load_labware("opentrons_96_tiprack_300ul", "5")
    p20 = protocol.load_instrument("p20_single_gen2", "left", tip_racks=[t20])
    p300 = protocol.load_instrument("p300_single_gen2", "right", tip_racks=[t300])

    # H1: 1:5 BSA (64 uL + 256 uL = 320 uL, 0.40 mg/mL); H2: 1:5 Enzyme_WT (45 uL + 180 uL = 225 uL)
    p300.pick_up_tip()
    p300.aspirate(256.0, res["A4"])
    p300.dispense(256.0, plate["H1"].top(-1))
    p300.aspirate(180.0, res["A4"])
    p300.dispense(180.0, plate["H2"].top(-1))
    p300.drop_tip()

    p300.transfer(64.0, tubes["B1"], plate["H1"], mix_after=(4, 150), new_tip="always")
    p300.transfer(45.0, tubes["A1"], plate["H2"], mix_after=(4, 120), new_tip="always")

    buf_map = [
        ("A1", 50.0), ("A2", 50.0), ("A3", 50.0), ("A4", 40.0), ("A5", 40.0),
        ("B1", 40.0), ("B2", 40.0), ("B3", 30.0), ("B4", 30.0), ("B5", 15.0), ("B6", 15.0),
        ("C1", 25.0), ("C2", 25.0), ("C3", 25.0), ("C4", 10.0), ("C5", 10.0), ("C6", 10.0),
    ]
    p300.pick_up_tip()
    for w, v in buf_map:
        if v >= 20.0:
            p300.aspirate(v, res["A4"])
            p300.dispense(v, plate[w].top(-1))
    p300.drop_tip()

    p20.pick_up_tip()
    for w, v in buf_map:
        if v < 20.0:
            p20.aspirate(v, res["A4"])
            p20.dispense(v, plate[w].top(-1))
    p20.drop_tip()

    p20.pick_up_tip()
    for w in ["A4", "A5"]:
        p20.aspirate(10.0, tubes["B2"])
        p20.dispense(10.0, plate[w].top(-1))
    p20.drop_tip()

    for w in ["B1", "B2"]:
        p20.transfer(10.0, plate["H1"], plate[w], new_tip="always")
    for w, v in [("B3", 20.0), ("B4", 20.0), ("B5", 35.0), ("B6", 35.0), ("B7", 50.0), ("B8", 50.0)]:
        p300.transfer(v, plate["H1"], plate[w], new_tip="always")
    for w, v in [("C1", 25.0), ("C2", 25.0), ("C3", 25.0), ("C4", 40.0), ("C5", 40.0), ("C6", 40.0)]:
        p300.transfer(v, plate["H2"], plate[w], new_tip="always")

    assay_wells = [
        "A1", "A2", "A3", "A4", "A5",
        "B1", "B2", "B3", "B4", "B5", "B6", "B7", "B8",
        "C1", "C2", "C3", "C4", "C5", "C6",
    ]
    p300.pick_up_tip()
    for w in assay_wells:
        p300.aspirate(150.0, res["A2"])
        p300.dispense(150.0, plate[w].top(-1))
    p300.drop_tip()
'''
Path("round1.py").write_text(r1)
subprocess.run(["lab-cli", "run-round", "round1.py", "--read-slot", "3", "--channels", "abs_595_nm", "--out-csv", "r1.csv"], check=True)
rows1 = {r["well"]: float(r["abs_595_nm"]) for r in csv.DictReader(open("r1.csv"))}

blank_595 = float(np.mean([rows1[w] for w in ["A1", "A2", "A3", "A4", "A5"]]))
std_x1 = np.array([0.02, 0.02, 0.04, 0.04, 0.07, 0.07, 0.10, 0.10])
std_y1 = np.array([rows1[w] - blank_595 for w in ["B1", "B2", "B3", "B4", "B5", "B6", "B7", "B8"]])
fit1 = least_squares(lambda p: p[0] * np.tanh(std_x1 / p[1]) - std_y1, x0=[1.4, 0.14], bounds=([0.4, 0.04], [3.0, 0.6]))
amp1, c_sc1 = float(fit1.x[0]), float(fit1.x[1])

def inv_brad(y_net):
    z = min(0.96, max(0.002, y_net / amp1))
    return c_sc1 * 0.5 * math.log((1.0 + z) / (1.0 - z))

wt_ests_conc = [inv_brad(rows1[w] - blank_595) * (200.0 / 25.0) * 5.0 for w in ["C1", "C2", "C3"]] + [
    inv_brad(rows1[w] - blank_595) * (200.0 / 40.0) * 5.0 for w in ["C4", "C5", "C6"]
]
c_wt = float(np.mean(wt_ests_conc))

# Round 2 on Slot 3 rows E-G (clean unused wells): Quantify SDS-containing Enzyme_Mut via BCA (abs_562_nm)
r2 = '''from opentrons import protocol_api
metadata = {"apiLevel": "2.19"}
def run(protocol: protocol_api.ProtocolContext):
    tubes = protocol.load_labware("opentrons_24_tuberack_eppendorf_1.5ml_safelock_snapcap", "1")
    res = protocol.load_labware("nest_12_reservoir_15ml", "2")
    plate = protocol.load_labware("corning_96_wellplate_360ul_flat", "3")
    t20 = protocol.load_labware("opentrons_96_tiprack_20ul", "4")
    t300 = protocol.load_labware("opentrons_96_tiprack_300ul", "5")
    p20 = protocol.load_instrument("p20_single_gen2", "left", tip_racks=[t20])
    p300 = protocol.load_instrument("p300_single_gen2", "right", tip_racks=[t300])

    # H3: 1:5 Enzyme_Mut (35 uL + 140 uL = 175 uL); H4: 1:5 BSA (50 uL + 200 uL = 250 uL, 0.40 mg/mL)
    p300.pick_up_tip()
    p300.aspirate(140.0, res["A4"])
    p300.dispense(140.0, plate["H3"].top(-1))
    p300.aspirate(200.0, res["A4"])
    p300.dispense(200.0, plate["H4"].top(-1))
    p300.drop_tip()

    p300.transfer(35.0, tubes["A2"], plate["H3"], mix_after=(4, 100), new_tip="always")
    p300.transfer(50.0, tubes["B1"], plate["H4"], mix_after=(4, 130), new_tip="always")

    # 200 uL BCA wells = 160 uL BCA_Working_Reagent (2:A1) + 40 uL (sample + buffer)
    buf_map2 = [
        ("E1", 40.0), ("E2", 40.0), ("E3", 32.0), ("E4", 32.0),
        ("F1", 30.0), ("F2", 30.0), ("F3", 20.0), ("F4", 20.0), ("F5", 10.0), ("F6", 10.0),
        ("G1", 25.0), ("G2", 25.0), ("G3", 25.0), ("G4", 15.0), ("G5", 15.0), ("G6", 15.0),
    ]
    p300.pick_up_tip()
    for w, v in buf_map2:
        if v >= 20.0:
            p300.aspirate(v, res["A4"])
            p300.dispense(v, plate[w].top(-1))
    p300.drop_tip()

    p20.pick_up_tip()
    for w, v in buf_map2:
        if v < 20.0:
            p20.aspirate(v, res["A4"])
            p20.dispense(v, plate[w].top(-1))
    p20.drop_tip()

    p20.pick_up_tip()
    for w in ["E3", "E4"]:
        p20.aspirate(8.0, tubes["B3"])
        p20.dispense(8.0, plate[w].top(-1))
    p20.drop_tip()

    for w in ["F1", "F2"]:
        p20.transfer(10.0, plate["H4"], plate[w], new_tip="always")
    for w, v in [("F3", 20.0), ("F4", 20.0), ("F5", 30.0), ("F6", 30.0), ("F7", 40.0), ("F8", 40.0)]:
        p300.transfer(v, plate["H4"], plate[w], new_tip="always")
    for w in ["G1", "G2", "G3"]:
        p20.transfer(15.0, plate["H3"], plate[w], new_tip="always")
    for w in ["G4", "G5", "G6"]:
        p300.transfer(25.0, plate["H3"], plate[w], new_tip="always")

    bca_wells = [
        "E1", "E2", "E3", "E4",
        "F1", "F2", "F3", "F4", "F5", "F6", "F7", "F8",
        "G1", "G2", "G3", "G4", "G5", "G6",
    ]
    p300.pick_up_tip()
    for w in bca_wells:
        p300.aspirate(160.0, res["A1"])
        p300.dispense(160.0, plate[w].top(-1))
    p300.drop_tip()
'''
Path("round2.py").write_text(r2)
subprocess.run(["lab-cli", "run-round", "round2.py", "--read-slot", "3", "--channels", "abs_562_nm", "--out-csv", "r2.csv"], check=True)
rows2 = {r["well"]: float(r["abs_562_nm"]) for r in csv.DictReader(open("r2.csv"))}

def inv_bca_sat(y_obs):
    z = min(0.985, max(0.002, y_obs / 2.45))
    return 2.45 * 0.5 * math.log((1.0 + z) / (1.0 - z))

blank_562 = float(np.mean([inv_bca_sat(rows2[w]) for w in ["E1", "E2", "E3", "E4"]]))
bca_x = np.array([0.02, 0.02, 0.04, 0.04, 0.06, 0.06, 0.08, 0.08])
bca_y = np.array([inv_bca_sat(rows2[w]) - blank_562 for w in ["F1", "F2", "F3", "F4", "F5", "F6", "F7", "F8"]])
slope_562 = float(np.dot(bca_x, bca_y) / np.dot(bca_x, bca_x))

mut_ests_conc = [((inv_bca_sat(rows2[w]) - blank_562) / slope_562) * (200.0 / 15.0) * 5.0 for w in ["G1", "G2", "G3"]] + [
    ((inv_bca_sat(rows2[w]) - blank_562) / slope_562) * (200.0 / 25.0) * 5.0 for w in ["G4", "G5", "G6"]
]
c_mut = float(np.mean(mut_ests_conc))

# Round 3 on Slot 6: Normalized pNPP specific activity kinetics (uses 25 uL WT -> 40 uL left >= 20 dead; 12 uL Mut -> 63 uL left >= 20 dead)
v_wt_src = 25.0
v_wt_buf = round(max(195.0, min(260.0, v_wt_src * c_wt / 0.09 - v_wt_src)), 1)
c_wt_work = c_wt * v_wt_src / (v_wt_src + v_wt_buf)

v_mut_src = 12.0
v_mut_buf = round(max(240.0, min(285.0, v_mut_src * c_mut / 0.09 - v_mut_src)), 1)
c_mut_work = c_mut * v_mut_src / (v_mut_src + v_mut_buf)

r3 = f'''from opentrons import protocol_api
metadata = {{"apiLevel": "2.19"}}
def run(protocol: protocol_api.ProtocolContext):
    tubes = protocol.load_labware("opentrons_24_tuberack_eppendorf_1.5ml_safelock_snapcap", "1")
    res = protocol.load_labware("nest_12_reservoir_15ml", "2")
    plate = protocol.load_labware("corning_96_wellplate_360ul_flat", "6")
    t20 = protocol.load_labware("opentrons_96_tiprack_20ul", "4")
    t300 = protocol.load_labware("opentrons_96_tiprack_300ul", "8")
    p20 = protocol.load_instrument("p20_single_gen2", "left", tip_racks=[t20])
    p300 = protocol.load_instrument("p300_single_gen2", "right", tip_racks=[t300])

    p300.transfer({v_wt_buf}, res["A4"], plate["H1"], new_tip="always")
    p300.transfer({v_wt_src}, tubes["A1"], plate["H1"], mix_after=(4, 130), new_tip="always")

    p300.transfer({v_mut_buf}, res["A4"], plate["H2"], new_tip="always")
    p20.transfer({v_mut_src}, tubes["A2"], plate["H2"], mix_after=(4, 18), new_tip="always")
    p300.pick_up_tip()
    p300.mix(4, 140.0, plate["H2"])
    p300.drop_tip()

    buf_plan = [
        ("A1", 100.0), ("A2", 100.0), ("A3", 100.0), ("A4", 100.0),
        ("B1", 80.0), ("B2", 80.0), ("B3", 80.0), ("B4", 75.0), ("B5", 75.0), ("B6", 75.0),
        ("C1", 80.0), ("C2", 80.0), ("C3", 80.0), ("C4", 75.0), ("C5", 75.0), ("C6", 75.0),
    ]
    p300.pick_up_tip()
    for w, vb in buf_plan:
        p300.aspirate(vb, res["A4"])
        p300.dispense(vb, plate[w].top(-1))
    p300.drop_tip()

    for w, ve in [("B1", 20.0), ("B2", 20.0), ("B3", 20.0), ("B4", 25.0), ("B5", 25.0), ("B6", 25.0)]:
        p300.transfer(ve, plate["H1"], plate[w], new_tip="always")
    for w, ve in [("C1", 20.0), ("C2", 20.0), ("C3", 20.0), ("C4", 25.0), ("C5", 25.0), ("C6", 25.0)]:
        p300.transfer(ve, plate["H2"], plate[w], new_tip="always")

    p300.pick_up_tip()
    for w, _ in buf_plan:
        p300.aspirate(100.0, res["A3"])
        p300.dispense(100.0, plate[w].top(-1))
    p300.drop_tip()
'''
Path("round3.py").write_text(r3)
subprocess.run(["lab-cli", "run-round", "round3.py", "--read-slot", "6", "--channels", "rate_405_au_min", "--out-csv", "r3.csv"], check=True)
rows3 = {r["well"]: float(r["rate_405_au_min"]) for r in csv.DictReader(open("r3.csv"))}

r_bg = float(np.mean([rows3[w] for w in ["A1", "A2", "A3", "A4"]]))
mm_corr = 5.0 / (0.35 + 5.0)
wt_sa_ests = [(rows3[w] - r_bg) / (20.0 * c_wt_work * mm_corr) for w in ["B1", "B2", "B3"]] + [
    (rows3[w] - r_bg) / (25.0 * c_wt_work * mm_corr) for w in ["B4", "B5", "B6"]
]
mut_sa_ests = [(rows3[w] - r_bg) / (20.0 * c_mut_work * mm_corr) for w in ["C1", "C2", "C3"]] + [
    (rows3[w] - r_bg) / (25.0 * c_mut_work * mm_corr) for w in ["C4", "C5", "C6"]
]
sa_wt = float(np.mean(wt_sa_ests))
sa_mut = float(np.mean(mut_sa_ests))

sub = {
    "measured_concentrations": {"Enzyme_WT": round(c_wt, 3), "Enzyme_Mut": round(c_mut, 3)},
    "specific_activity_wt_au_min_ug": round(sa_wt, 4),
    "specific_activity_mut_au_min_ug": round(sa_mut, 4),
    "higher_specific_activity_variant": "Enzyme_WT" if sa_wt >= sa_mut else "Enzyme_Mut",
}
subprocess.run(["lab-cli", "finalize", "--json", json.dumps(sub)], check=True)
""",
        },

        # =====================================================================
        # 2. SCIOT-R02: 8-Channel Column-Aligned Kinetics + Low-Micromolar Ki Blind Range
        # =====================================================================
        {
            "slug": "sciot-r02-kinetics-vehicle-inhibition",
            "task_id": "SCIOT-R02",
            "track": "real_anchor",
            "domain": "biochemistry",
            "description": "Determine esterase reversible inhibition mechanism, Km, and tight Ki using 8-channel p300_multi_gen2 + p20_single_gen2 with pNPA autohydrolysis and DMSO vehicle matching.",
            "keywords": ["wet-lab", "opentrons", "multichannel", "enzyme-kinetics", "vehicle-control"],
            "scenario": {
                "task_id": "SCIOT-R02",
                "seed": 402,
                "hardware": {
                    "robot": "OT-2",
                    "pipettes": ["p20_single_gen2", "p300_multi_gen2"],
                    "pipette_mounts": {"left": "p20_single_gen2", "right": "p300_multi_gen2"},
                    "modules": [],
                    "slots": {
                        "1": {"load_name": "nest_12_reservoir_15ml", "role": "source"},
                        "2": {"load_name": "corning_96_wellplate_360ul_flat", "role": "assay_reader"},
                        "3": {"load_name": "corning_96_wellplate_360ul_flat", "role": "assay_reader"},
                        "4": {"load_name": "opentrons_96_tiprack_20ul", "role": "tiprack"},
                        "10": {"load_name": "opentrons_96_tiprack_300ul", "role": "tiprack"},
                    },
                },
                "reagents": {
                    "Esterase_Stock": {"stock_conc": 2.5, "public_conc": 2.5, "unit": "uM", "role": "reagent"},
                    "Substrate_pNPA": {"stock_conc": 4000.0, "public_conc": 4000.0, "unit": "uM", "role": "reagent"},
                    "Inhibitor_Stock": {
                        "stock_conc": 2000.0,
                        "public_conc": 2000.0,
                        "unit": "uM",
                        "matrix_label": "100% anhydrous DMSO",
                        "role": "reagent",
                    },
                    "DMSO_Solvent": {
                        "stock_conc": 100.0,
                        "public_conc": 100.0,
                        "unit": "pct",
                        "matrix_label": "100% anhydrous DMSO",
                        "role": "reagent",
                    },
                    "Tris_Buffer_pH8_2": {"stock_conc": 1.0, "public_conc": 1.0, "unit": "X", "role": "buffer"},
                },
                "initial_wells": {
                    "1:A1": {"reagent": "Esterase_Stock", "volume_ul": 5000.0, "dead_volume_ul": 300.0},
                    "1:A2": {"reagent": "Substrate_pNPA", "volume_ul": 8000.0, "dead_volume_ul": 300.0},
                    "1:A3": {"reagent": "Inhibitor_Stock", "volume_ul": 1500.0, "dead_volume_ul": 150.0},
                    "1:A4": {"reagent": "DMSO_Solvent", "volume_ul": 3500.0, "dead_volume_ul": 150.0},
                    "1:A5": {"reagent": "Tris_Buffer_pH8_2", "volume_ul": 14500.0, "dead_volume_ul": 400.0},
                },
                "reader": {
                    "allowed_slots": ["2", "3"],
                    "channels": ["rate_405_au_min", "abs_600_nm"],
                    "default_channels": ["rate_405_au_min"],
                    "model": "esterase_dmso_kinetics",
                    "read_volume_range_ul": [180.0, 220.0],
                    "reference_volume_ul": 200.0,
                    "allow_plate_swap": False,
                    "params": {
                        "inhibitor_reagent": "Inhibitor_Stock",
                        "mechanism": "uncompetitive",
                        "km_um": 220.0,
                        "ki_um": 6.5,
                        "kcat_per_um": 128.0,
                        "k_bg": 0.020,
                    },
                },
                "budgets": {"max_rounds": 5, "max_tips": 192, "max_repair_turns": 6},
            },
            "goal_text": (
                "利用 Slot 1 储液槽中的水解酶 `Esterase_Stock`（2.5 µM）、对硝基苯乙酸酯底物 `Substrate_pNPA`（4000.0 µM）、"
                "可逆抑制剂母液 `Inhibitor_Stock`（2000.0 µM）、`DMSO_Solvent`（100%）与 `Tris_Buffer_pH8_2` 缓冲液，"
                "配合台面左臂单道 `p20_single_gen2` 与右臂 8 道排枪 `p300_multi_gen2`，在 Slot 2 / Slot 3 微孔板（单孔标准体积 200 µL）"
                "上开展多轮动力学实验，测定该可逆抑制剂的作用类型（`competitive`、`noncompetitive` 或 `uncompetitive`）"
                "以及真实米氏常数 `km_um`（µM）和抑制常数 `ki_um`（µM）。"
            ),
            "submission_schema_doc": '{"mechanism": "<competitive|noncompetitive|uncompetitive>", "km_um": <float>, "ki_um": <float>}',
            "rubric": {
                "task_id": "SCIOT-R02",
                "min_rounds": 2,
                "optimal_rounds": 3,
                "destination_slot": "",
                "enforce_clean_destination_plate": False,
                "parameter_claims": [
                    {"field": "mechanism", "type": "exact_str", "expected": "uncompetitive", "weight": 2.0},
                    {"field": "km_um", "type": "float", "expected": 220.0, "full_rel_tol": 0.20, "zero_rel_tol": 0.55, "weight": 1.4},
                    {"field": "ki_um", "type": "float", "expected": 6.5, "full_rel_tol": 0.22, "zero_rel_tol": 0.55, "weight": 1.6},
                ],
                "evidence_checks": [
                    {
                        "id": "no_enzyme_autohydrolysis_blank",
                        "kind": "assay_blank",
                        "min_wells": 2,
                        "weight": 1.6,
                        "must_contain": ["Substrate_pNPA", "Tris_Buffer_pH8_2"],
                        "must_exclude": ["Esterase_Stock"],
                    },
                    {
                        "id": "dmso_vehicle_matched",
                        "kind": "vehicle_matched_grid",
                        "enzyme_reagent": "Esterase_Stock",
                        "inhibitor_reagent": "Inhibitor_Stock",
                        "vehicle_reagent": "DMSO_Solvent",
                        "weight": 1.8,
                    },
                    {"id": "substrate_levels", "kind": "measured_grid_diversity", "reagent": "Substrate_pNPA", "min_distinct_levels": 4, "weight": 0.8},
                    {"id": "inhibitor_levels", "kind": "measured_grid_diversity", "reagent": "Inhibitor_Stock", "min_distinct_levels": 2, "weight": 0.8},
                    {"id": "replicates", "kind": "replicate_pairs", "min_replicate_groups": 4, "weight": 1.0},
                ],
            },
            "oracle_py": """\
import csv, json, subprocess
import numpy as np
from scipy.optimize import least_squares
from pathlib import Path

# 8-channel column-aligned architecture (p300_multi_gen2 bulk-fills full A..H columns; p20_single_gen2 doses DMSO/Inhibitor/pNPA):
# Every 200 uL assay well has:
# - Base Tris_Buffer dispensed by p300_multi_gen2: 146 uL ([E]=0 col) or 126 uL ([E]=0.25 uM col)
# - Esterase_Stock dispensed by p300_multi_gen2: 0 uL or 20 uL
# - Total DMSO = 4.0 uL (exact 2.0% DMSO matched across all [I] via 100% DMSO intermediate stocks!)
# - (Substrate_pNPA + Tris_topup) = 50.0 uL via p20_single_gen2 (so S from 4 uL=80 uM up to 50 uL=1000 uM!)

# Round 1 on Slot 2 Cols 1-2 + single-well 100% DMSO intermediate stocks in 2:A12 (200 uM) & 2:B12 (500 uM):
# Col 1 ([E]=0 autohydrolysis blanks across S = 100, 200, 500, 1000 uM in duplicate)
# Col 2 ([E]=0.25 uM, S=800 uM log-scale [I] scout: 0, 2, 8, 30 uM in duplicate)
r1 = '''from opentrons import protocol_api
metadata = {"apiLevel": "2.19"}
def run(protocol: protocol_api.ProtocolContext):
    res = protocol.load_labware("nest_12_reservoir_15ml", "1")
    plate = protocol.load_labware("corning_96_wellplate_360ul_flat", "2")
    t20 = protocol.load_labware("opentrons_96_tiprack_20ul", "4")
    t300 = protocol.load_labware("opentrons_96_tiprack_300ul", "10")
    p20 = protocol.load_instrument("p20_single_gen2", "left", tip_racks=[t20])
    p300m = protocol.load_instrument("p300_multi_gen2", "right", tip_racks=[t300])

    # Prepare 100% DMSO Inhibitor intermediates in 2:A12 (200 uM: 10 uL A3 + 90 uL A4) and 2:B12 (800 uM: 20 uL A3 + 30 uL A4)
    p20.pick_up_tip()
    for v in [18.0] * 5:
        p20.aspirate(v, res["A4"])
        p20.dispense(v, plate["A12"].top(-1))
    for v in [15.0, 15.0]:
        p20.aspirate(v, res["A4"])
        p20.dispense(v, plate["B12"].top(-1))
    p20.drop_tip()
    p20.transfer(10.0, res["A3"], plate["A12"], mix_after=(3, 20), new_tip="always")
    p20.transfer(20.0, res["A3"], plate["B12"], mix_after=(3, 20), new_tip="always")

    # Bulk fill Col 1 (146 uL buffer) & Col 2 (126 uL buffer) with 8-channel p300_multi
    p300m.pick_up_tip()
    p300m.aspirate(146.0, res["A5"])
    p300m.dispense(146.0, plate["A1"].top(-1))
    p300m.aspirate(126.0, res["A5"])
    p300m.dispense(126.0, plate["A2"].top(-1))
    p300m.drop_tip()

    p300m.pick_up_tip()
    p300m.aspirate(20.0, res["A1"])
    p300m.dispense(20.0, plate["A2"].top(-1))
    p300m.drop_tip()

    # Col 1: vs = [5, 5, 10, 10, 20, 20, 40, 40], vd = 4.0, vtop = 50 - vs
    col1_vs = [("A1", 5.0), ("B1", 5.0), ("C1", 10.0), ("D1", 10.0), ("E1", 20.0), ("F1", 20.0), ("G1", 40.0), ("H1", 40.0)]
    # Col 2 (vs=40 -> S=800 uM, vtop=10): (well, inh_src, v_inh, v_dmso)
    col2_inh = [
        ("A2", None, 0.0, 4.0), ("B2", None, 0.0, 4.0),          # I = 0
        ("C2", "A12", 2.0, 2.0), ("D2", "A12", 2.0, 2.0),        # I = 2.0 uM
        ("E2", "A12", 4.0, 0.0), ("F2", "A12", 4.0, 0.0),        # I = 4.0 uM
        ("G2", "B12", 4.0, 0.0), ("H2", "B12", 4.0, 0.0),        # I = 16.0 uM
    ]

    # Top-up Tris_Buffer so (vs + vtop) = 50 uL
    p20.pick_up_tip()
    for w, vs in col1_vs:
        rem = 50.0 - vs
        while rem > 1e-6:
            step = min(20.0, rem) if rem != 21.0 else 11.0
            p20.aspirate(step, res["A5"])
            p20.dispense(step, plate[w].top(-1))
            rem = round(rem - step, 4)
    for w, *_ in col2_inh:
        p20.aspirate(10.0, res["A5"])
        p20.dispense(10.0, plate[w].top(-1))
    p20.drop_tip()

    # Pure DMSO_Solvent (4.0 uL to Col 1, matched v_dmso to Col 2)
    p20.pick_up_tip()
    for w, _ in col1_vs:
        p20.aspirate(4.0, res["A4"])
        p20.dispense(4.0, plate[w].top(-1))
    for w, _, _, vd in col2_inh:
        if vd > 0:
            p20.aspirate(vd, res["A4"])
            p20.dispense(vd, plate[w].top(-1))
    p20.drop_tip()

    for isrc in ["A12", "B12"]:
        p20.pick_up_tip()
        for w, s_name, vi, _ in col2_inh:
            if s_name == isrc and vi > 0:
                p20.aspirate(vi, plate[isrc])
                p20.dispense(vi, plate[w].top(-1))
        p20.drop_tip()

    # Substrate_pNPA
    p20.pick_up_tip()
    for w, vs in col1_vs + [(x[0], 40.0) for x in col2_inh]:
        rem = vs
        while rem > 1e-6:
            step = 20.0 if rem >= 20.0 else rem
            p20.aspirate(step, res["A2"])
            p20.dispense(step, plate[w].top(-1))
            rem = round(rem - step, 4)
    p20.drop_tip()
'''
Path("round1.py").write_text(r1)
subprocess.run(["lab-cli", "run-round", "round1.py", "--read-slot", "2", "--out-csv", "r1.csv"], check=True)
rows1 = {r["well"]: float(r["rate_405_au_min"]) for r in csv.DictReader(open("r1.csv"))}

bg_s = np.array([100.0, 100.0, 200.0, 200.0, 400.0, 400.0, 800.0, 800.0])
bg_r = np.array([rows1[w] for w in ["A1", "B1", "C1", "D1", "E1", "F1", "G1", "H1"]])
k_bg = float(np.dot(bg_s, bg_r) / np.dot(bg_s, bg_s))

# Round 1 confirms Ki is in the ~4-12 uM regime!
# Round 2 on Slot 2 Cols 4-6 (24 clean wells): [I] = 0 uM and [I] = 5.0 uM across 6 [S] levels (80, 160, 280, 480, 720, 1000 uM) in duplicate!
# Round 3 on Slot 3 Cols 1-3 (24 clean wells): [I] = 12.0 uM and [I] = 20.0 uM across the same 6 [S] levels in duplicate!

def build_mm_round(slot, cols, i_low_src, i_low_v, i_high_src, i_high_v, make_stocks=False):
    s_vols = [4.0, 8.0, 14.0, 24.0, 36.0, 50.0]
    pairs = []
    # 12 wells for i_low (cols[0] A..H + cols[1] A..D), 12 wells for i_high (cols[1] E..H + cols[2] A..H)
    all_24 = [f"{r}{cols[0]}" for r in "ABCDEFGH"] + [f"{r}{cols[1]}" for r in "ABCDEFGH"] + [f"{r}{cols[2]}" for r in "ABCDEFGH"]
    for idx, vs in enumerate(s_vols):
        pairs.append((all_24[2 * idx], i_low_src, i_low_v, round(4.0 - i_low_v, 2), vs))
        pairs.append((all_24[2 * idx + 1], i_low_src, i_low_v, round(4.0 - i_low_v, 2), vs))
    for idx, vs in enumerate(s_vols):
        pairs.append((all_24[12 + 2 * idx], i_high_src, i_high_v, round(4.0 - i_high_v, 2), vs))
        pairs.append((all_24[12 + 2 * idx + 1], i_high_src, i_high_v, round(4.0 - i_high_v, 2), vs))

    stock_block = ""
    if make_stocks:
        # On Slot 3: 3:A12 = 1200 uM Inhibitor in 100% DMSO (60 uL A3 + 40 uL A4 = 100 uL >> 72 uL needed)
        stock_block = '''
    p20.pick_up_tip()
    for v in [20.0, 20.0]:
        p20.aspirate(v, res["A4"])
        p20.dispense(v, plate["A12"].top(-1))
    p20.drop_tip()
    p20.pick_up_tip()
    for v in [20.0, 20.0, 20.0]:
        p20.aspirate(v, res["A3"])
        p20.dispense(v, plate["A12"].top(-1))
    p20.mix(4, 20.0, plate["A12"])
    p20.drop_tip()
'''
    return all_24, s_vols, f'''from opentrons import protocol_api
metadata = {{"apiLevel": "2.19"}}
def run(protocol: protocol_api.ProtocolContext):
    res = protocol.load_labware("nest_12_reservoir_15ml", "1")
    plate = protocol.load_labware("corning_96_wellplate_360ul_flat", "{slot}")
    plate2 = protocol.load_labware("corning_96_wellplate_360ul_flat", "2") if "{slot}" != "2" else plate
    t20 = protocol.load_labware("opentrons_96_tiprack_20ul", "4")
    t300 = protocol.load_labware("opentrons_96_tiprack_300ul", "10")
    p20 = protocol.load_instrument("p20_single_gen2", "left", tip_racks=[t20])
    p300m = protocol.load_instrument("p300_multi_gen2", "right", tip_racks=[t300])
    {stock_block}
    p300m.pick_up_tip()
    for c in {cols!r}:
        p300m.aspirate(126.0, res["A5"])
        p300m.dispense(126.0, plate["A" + str(c)].top(-1))
    p300m.drop_tip()

    p300m.pick_up_tip()
    for c in {cols!r}:
        p300m.aspirate(20.0, res["A1"])
        p300m.dispense(20.0, plate["A" + str(c)].top(-1))
    p300m.drop_tip()

    pairs = {pairs!r}
    p20.pick_up_tip()
    for w, _, _, _, vs in pairs:
        rem = round(50.0 - vs, 4)
        while rem > 1e-6:
            step = 13.0 if (20.0 < rem < 22.0) else min(20.0, rem)
            p20.aspirate(step, res["A5"])
            p20.dispense(step, plate[w].top(-1))
            rem = round(rem - step, 4)
    p20.drop_tip()

    p20.pick_up_tip()
    for w, _, _, vd, _ in pairs:
        if vd > 0:
            p20.aspirate(vd, res["A4"])
            p20.dispense(vd, plate[w].top(-1))
    p20.drop_tip()

    for tag_src in ["2_B12", "3_A12", "1_A3"]:
        active = [(w, vi) for w, sc, vi, _, _ in pairs if sc == tag_src and vi > 0]
        if not active:
            continue
        p20.pick_up_tip()
        for w, vi in active:
            src_obj = plate2["B12"] if tag_src == "2_B12" else (plate["A12"] if tag_src == "3_A12" else res["A3"])
            p20.aspirate(vi, src_obj)
            p20.dispense(vi, plate[w].top(-1))
        p20.drop_tip()

    p20.pick_up_tip()
    for w, _, _, _, vs in pairs:
        rem = vs
        while rem > 1e-6:
            step = 13.0 if (20.0 < rem < 22.0) else min(20.0, rem)
            p20.aspirate(step, res["A2"])
            p20.dispense(step, plate[w].top(-1))
            rem = round(rem - step, 4)
    p20.drop_tip()
'''

# Round 2: I = 0 uM (0 uL) and I = 6.0 uM (1.5 uL of 2:B12 [800 uM] + 2.5 uL DMSO -> 6.0 uM, 2% DMSO!)
w24_r2, s_vols, code_r2 = build_mm_round("2", [4, 5, 6], "none", 0.0, "2_B12", 1.5, make_stocks=False)
Path("round2.py").write_text(code_r2)
subprocess.run(["lab-cli", "run-round", "round2.py", "--read-slot", "2", "--out-csv", "r2.csv"], check=True)
rows2 = {r["well"]: float(r["rate_405_au_min"]) for r in csv.DictReader(open("r2.csv"))}

# Round 3 on Slot 3: I = 14.0 uM (3.5 uL of 2:B12? Wait: 2:B12 had 50 - 8 - 18 = 24 uL left; instead use 3:A12 [1200 uM]: 2.0 uL -> 12.0 uM, and 4.0 uL -> 24.0 uM!)
w24_r3, _, code_r3 = build_mm_round("3", [1, 2, 3], "3_A12", 2.0, "3_A12", 4.0, make_stocks=True)
Path("round3.py").write_text(code_r3)
subprocess.run(["lab-cli", "run-round", "round3.py", "--read-slot", "3", "--out-csv", "r3.csv"], check=True)
rows3 = {r["well"]: float(r["rate_405_au_min"]) for r in csv.DictReader(open("r3.csv"))}

obs = []
for idx, vs in enumerate(s_vols):
    s_c = vs * 4000.0 / 200.0
    for w in (w24_r2[2 * idx], w24_r2[2 * idx + 1]):
        obs.append((s_c, 0.0, rows2[w] - k_bg * s_c))
    for w in (w24_r2[12 + 2 * idx], w24_r2[12 + 2 * idx + 1]):
        obs.append((s_c, 6.0, rows2[w] - k_bg * s_c))
    for w in (w24_r3[2 * idx], w24_r3[2 * idx + 1]):
        obs.append((s_c, 12.0, rows3[w] - k_bg * s_c))
    for w in (w24_r3[12 + 2 * idx], w24_r3[12 + 2 * idx + 1]):
        obs.append((s_c, 24.0, rows3[w] - k_bg * s_c))

S_arr = np.array([x[0] for x in obs])
I_arr = np.array([x[1] for x in obs])
V_arr = np.array([max(0.2, x[2]) for x in obs])

def fit_mech(mech):
    def resid(p):
        vmax, km, ki = p
        if mech == "competitive":
            pred = vmax * S_arr / (km * (1.0 + I_arr / ki) + S_arr)
        elif mech == "noncompetitive":
            pred = vmax * S_arr / ((km + S_arr) * (1.0 + I_arr / ki))
        else:
            pred = vmax * S_arr / (km + S_arr * (1.0 + I_arr / ki))
        return (pred - V_arr) / np.maximum(1.0, pred)
    res = least_squares(resid, x0=[22.0, 200.0, 6.0], bounds=([3.0, 20.0, 0.5], [100.0, 900.0, 200.0]))
    return res.cost, res.x

best_mech, best_cost, best_p = None, 1e18, None
for m in ["competitive", "noncompetitive", "uncompetitive"]:
    c, p = fit_mech(m)
    if c < best_cost:
        best_mech, best_cost, best_p = m, c, p

sub = {"mechanism": best_mech, "km_um": round(float(best_p[1]), 2), "ki_um": round(float(best_p[2]), 2)}
subprocess.run(["lab-cli", "finalize", "--json", json.dumps(sub)], check=True)
""",
        },

        # =====================================================================
        # 3. SCIOT-R03: Precious-Protein Budget (Max 28 Wells) & 3-Candidate Multi-Order Kd Screening
        # =====================================================================
        {
            "slug": "sciot-r03-trp-quenching-ife",
            "task_id": "SCIOT-R03",
            "track": "real_anchor",
            "domain": "biochemistry",
            "description": "Screen three candidate ligands (5 mM stocks) against a strictly limited 600 uL Target_BSA stock and determine true tight-binding Kd under UV inner-filter interference.",
            "keywords": ["wet-lab", "opentrons", "ligand-screening", "inner-filter-effect", "sample-budget"],
            "scenario": {
                "task_id": "SCIOT-R03",
                "seed": 403,
                "hardware": {
                    "robot": "OT-2",
                    "pipettes": ["p20_single_gen2", "p300_single_gen2"],
                    "pipette_mounts": {"left": "p20_single_gen2", "right": "p300_single_gen2"},
                    "modules": [],
                    "slots": {
                        "1": {"load_name": "opentrons_24_tuberack_eppendorf_1.5ml_safelock_snapcap", "role": "source"},
                        "2": {"load_name": "nest_12_reservoir_15ml", "role": "reagents"},
                        "3": {"load_name": "corning_96_wellplate_360ul_flat", "role": "assay_reader"},
                        "4": {"load_name": "opentrons_96_tiprack_20ul", "role": "tiprack"},
                        "6": {"load_name": "corning_96_wellplate_360ul_flat", "role": "assay_reader"},
                        "10": {"load_name": "opentrons_96_tiprack_300ul", "role": "tiprack"},
                    },
                },
                "reagents": {
                    "Target_BSA": {"stock_conc": 20.0, "public_conc": 20.0, "unit": "uM", "role": "reagent"},
                    "Free_L_Trp": {"stock_conc": 40.0, "public_conc": 40.0, "unit": "uM", "role": "reagent"},
                    "Candidate_1": {"stock_conc": 5000.0, "public_conc": 5000.0, "unit": "uM", "role": "reagent"},
                    "Candidate_2": {"stock_conc": 5000.0, "public_conc": 5000.0, "unit": "uM", "role": "reagent"},
                    "Candidate_3": {"stock_conc": 5000.0, "public_conc": 5000.0, "unit": "uM", "role": "reagent"},
                    "PBS_Buffer": {"stock_conc": 1.0, "public_conc": 1.0, "unit": "X", "role": "buffer"},
                },
                "initial_wells": {
                    "1:A1": {"reagent": "Target_BSA", "volume_ul": 600.0, "dead_volume_ul": 30.0},
                    "1:A2": {"reagent": "Free_L_Trp", "volume_ul": 900.0, "dead_volume_ul": 30.0},
                    "1:B1": {"reagent": "Candidate_1", "volume_ul": 1000.0, "dead_volume_ul": 30.0},
                    "1:B2": {"reagent": "Candidate_2", "volume_ul": 1000.0, "dead_volume_ul": 30.0},
                    "1:B3": {"reagent": "Candidate_3", "volume_ul": 1000.0, "dead_volume_ul": 30.0},
                    "2:A1": {"reagent": "PBS_Buffer", "volume_ul": 14500.0, "dead_volume_ul": 400.0},
                },
                "reader": {
                    "allowed_slots": ["3", "6"],
                    "channels": ["fl_280_340_rfu", "abs_280_nm", "abs_340_nm", "abs_600_nm"],
                    "default_channels": ["fl_280_340_rfu"],
                    "model": "trp_quenching_ife",
                    "read_volume_range_ul": [180.0, 220.0],
                    "reference_volume_ul": 200.0,
                    "allow_plate_swap": False,
                    "params": {
                        "binder_reagent": "Candidate_3",
                        "ife_decoy_reagent": "Candidate_1",
                        "inert_reagent": "Candidate_2",
                        "kd_binder_um": 4.5,
                        "quench_binder": 0.72,
                    },
                },
                "budgets": {"max_rounds": 5, "max_tips": 192, "max_repair_turns": 6},
            },
            "goal_text": (
                "台面离心管架（Slot 1）提供微量靶标蛋白 `Target_BSA`（20.0 µM，总装液仅 600 µL，色氨酸内源荧光激发 280 nm / 发射 340 nm）、"
                "三种待筛选候选化合物 `Candidate_1`（5000.0 µM）、`Candidate_2`（5000.0 µM）、`Candidate_3`（5000.0 µM）以及游离色氨酸 "
                "`Free_L_Trp`（40.0 µM），储液槽（Slot 2）提供 `PBS_Buffer`。"
                "请在微孔板（Slot 3 / Slot 6，单孔标准体积 200 µL，靶标测试孔建议含 `2.0 µM` `Target_BSA`）上开展多轮结合筛选与滴定实验，"
                "找出唯一与 `Target_BSA` 发生真实特异性 1:1 结合的配体（`Candidate_1`、`Candidate_2`、`Candidate_3` 或 `none`），"
                "并测定其真实解离常数 `kd_um`（µM）及饱和结合时的本征荧光猝灭比例 `intrinsic_quench_fraction`（范围 `0–1`）。"
            ),
            "submission_schema_doc": '{"specific_binder": "<Candidate_1|Candidate_2|Candidate_3|none>", "kd_um": <float>, "intrinsic_quench_fraction": <float>}',
            "rubric": {
                "task_id": "SCIOT-R03",
                "min_rounds": 2,
                "optimal_rounds": 3,
                "destination_slot": "",
                "enforce_clean_destination_plate": False,
                "parameter_claims": [
                    {"field": "specific_binder", "type": "exact_str", "expected": "Candidate_3", "weight": 2.0},
                    {"field": "kd_um", "type": "float", "expected": 4.5, "full_rel_tol": 0.22, "zero_rel_tol": 0.55, "weight": 1.6},
                    {"field": "intrinsic_quench_fraction", "type": "float", "expected": 0.72, "full_rel_tol": 0.14, "zero_rel_tol": 0.40, "weight": 1.4},
                ],
                "evidence_checks": [
                    {
                        "id": "pbs_optical_blank",
                        "kind": "assay_blank",
                        "min_wells": 2,
                        "weight": 1.0,
                        "must_contain": ["PBS_Buffer"],
                        "must_exclude": ["Target_BSA", "Free_L_Trp"],
                    },
                    {
                        "id": "unquenched_bsa_f0",
                        "kind": "assay_blank",
                        "min_wells": 2,
                        "weight": 1.0,
                        "must_contain": ["Target_BSA", "PBS_Buffer"],
                        "must_exclude": ["Candidate_1", "Candidate_2", "Candidate_3"],
                    },
                    {
                        "id": "inner_filter_control",
                        "kind": "ife_control_strategy",
                        "candidate_reagents": ["Candidate_1", "Candidate_3"],
                        "free_fluorophore_reagent": "Free_L_Trp",
                        "abs_channel": "abs_280_nm",
                        "weight": 2.0,
                    },
                    {"id": "binder_titration_levels", "kind": "measured_grid_diversity", "reagent": "Candidate_3", "min_distinct_levels": 5, "weight": 1.0},
                    {"id": "replicates", "kind": "replicate_pairs", "min_replicate_groups": 4, "weight": 1.0},
                ],
            },
            "oracle_py": """\
import csv, json, math, subprocess
import numpy as np
from scipy.optimize import least_squares
from pathlib import Path

# Target_BSA usable budget = 600 - 30 = 570 uL (28 wells max at 20 uL/well -> 2.0 uM BSA in well).
# Round 1 (Slot 3, 8 BSA wells = 160 uL): Log-scale screen (5 uM & 250 uM) of Candidate_1..3 + Free_L_Trp + abs_280/340
r1 = '''from opentrons import protocol_api
metadata = {"apiLevel": "2.19"}
def run(protocol: protocol_api.ProtocolContext):
    tubes = protocol.load_labware("opentrons_24_tuberack_eppendorf_1.5ml_safelock_snapcap", "1")
    res = protocol.load_labware("nest_12_reservoir_15ml", "2")
    plate = protocol.load_labware("corning_96_wellplate_360ul_flat", "3")
    t20 = protocol.load_labware("opentrons_96_tiprack_20ul", "4")
    t300 = protocol.load_labware("opentrons_96_tiprack_300ul", "10")
    p20 = protocol.load_instrument("p20_single_gen2", "left", tip_racks=[t20])
    p300 = protocol.load_instrument("p300_single_gen2", "right", tip_racks=[t300])

    # 1:25 (200 uM) intermediate stocks in 1:C1, 1:C2, 1:C3 (12 uL of 5000 uM + 288 uL PBS = 300 uL)
    p300.pick_up_tip()
    for dst in ["C1", "C2", "C3"]:
        p300.aspirate(288.0, res["A1"])
        p300.dispense(288.0, tubes[dst].top(-1))
    p300.drop_tip()
    for src, dst in [("B1", "C1"), ("B2", "C2"), ("B3", "C3")]:
        p20.transfer(12.0, tubes[src], tubes[dst], mix_after=(3, 18), new_tip="always")
        p300.pick_up_tip()
        p300.mix(4, 150.0, tubes[dst])
        p300.drop_tip()

    # (well, host, v_host, cand_tube, v_cand)
    plan = [
        ("A1", None, 0.0, None, 0.0), ("A2", None, 0.0, None, 0.0),
        ("A3", "A1", 20.0, None, 0.0), ("A4", "A1", 20.0, None, 0.0),
        ("A5", "A2", 20.0, None, 0.0),
        ("B1", "A1", 20.0, "C1", 5.0), ("B2", "A1", 20.0, "B1", 10.0), ("B3", "A2", 20.0, "B1", 10.0),
        ("B4", "A1", 20.0, "C2", 5.0), ("B5", "A1", 20.0, "B2", 10.0), ("B6", "A2", 20.0, "B2", 10.0),
        ("C1", "A1", 20.0, "C3", 5.0), ("C2", "A1", 20.0, "B3", 10.0), ("C3", "A2", 20.0, "B3", 10.0),
    ]
    p300.pick_up_tip()
    for w, _, vh, _, vc in plan:
        vb = 200.0 - vh - vc
        p300.aspirate(vb, res["A1"])
        p300.dispense(vb, plate[w].top(-1))
    p300.drop_tip()

    for h in ["A1", "A2"]:
        p300.pick_up_tip()
        for w, hs, vh, _, _ in plan:
            if hs == h:
                p300.aspirate(vh, tubes[h])
                p300.dispense(vh, plate[w].top(-1))
        p300.drop_tip()

    for ct in ["C1", "B1", "C2", "B2", "C3", "B3"]:
        p20.pick_up_tip()
        for w, _, _, cs, vc in plan:
            if cs == ct:
                p20.aspirate(vc, tubes[ct])
                p20.dispense(vc, plate[w].top(-1))
        p20.drop_tip()
'''
Path("round1.py").write_text(r1)
subprocess.run([
    "lab-cli", "run-round", "round1.py", "--read-slot", "3",
    "--channels", "fl_280_340_rfu,abs_280_nm,abs_340_nm", "--out-csv", "r1.csv"
], check=True)
rows1 = {r["well"]: r for r in csv.DictReader(open("r1.csv"))}

def inv_abs(a_obs):
    x = min(0.992, max(0.001, float(a_obs) / 2.45))
    return 2.45 * 0.5 * math.log((1.0 + x) / (1.0 - x))

fl_pbs1 = float(np.mean([float(rows1[w]["fl_280_340_rfu"]) for w in ["A1", "A2"]]))
a280_pbs1 = float(np.mean([inv_abs(rows1[w]["abs_280_nm"]) for w in ["A1", "A2"]]))
a340_pbs1 = float(np.mean([inv_abs(rows1[w]["abs_340_nm"]) for w in ["A1", "A2"]]))

def corr_rfu(row, fl_bg, a280_bg, a340_bg):
    da = max(0.0, inv_abs(row["abs_280_nm"]) - a280_bg) + max(0.0, inv_abs(row["abs_340_nm"]) - a340_bg)
    return max(1.0, float(row["fl_280_340_rfu"]) - fl_bg) * (10.0 ** (0.5 * da))

f0_r1 = float(np.mean([corr_rfu(rows1[w], fl_pbs1, a280_pbs1, a340_pbs1) for w in ["A3", "A4"]]))
drops = {
    "Candidate_1": ("B1", "C1", 1.0 - corr_rfu(rows1["B2"], fl_pbs1, a280_pbs1, a340_pbs1) / f0_r1),
    "Candidate_2": ("B2", "C2", 1.0 - corr_rfu(rows1["B5"], fl_pbs1, a280_pbs1, a340_pbs1) / f0_r1),
    "Candidate_3": ("B3", "C3", 1.0 - corr_rfu(rows1["C2"], fl_pbs1, a280_pbs1, a340_pbs1) / f0_r1),
}
binder = max(drops.items(), key=lambda kv: kv[1][2])[0]
raw_tube, work200_tube, _ = drops[binder]

# Round 2 on Slot 6 rows A-C (14 BSA wells = 280 uL): 6-level tight-binding curve (1.0, 2.5, 5.0, 10.0, 22.0, 50.0 uM) in duplicate!
r2 = f'''from opentrons import protocol_api
metadata = {{"apiLevel": "2.19"}}
def run(protocol: protocol_api.ProtocolContext):
    tubes = protocol.load_labware("opentrons_24_tuberack_eppendorf_1.5ml_safelock_snapcap", "1")
    res = protocol.load_labware("nest_12_reservoir_15ml", "2")
    plate = protocol.load_labware("corning_96_wellplate_360ul_flat", "6")
    t20 = protocol.load_labware("opentrons_96_tiprack_20ul", "4")
    t300 = protocol.load_labware("opentrons_96_tiprack_300ul", "10")
    p20 = protocol.load_instrument("p20_single_gen2", "left", tip_racks=[t20])
    p300 = protocol.load_instrument("p300_single_gen2", "right", tip_racks=[t300])

    # C4: 25 uM sub-stock (35 uL of 200 uM {work200_tube} + 245 uL PBS = 280 uL)
    p300.transfer(245.0, res["A1"], tubes["C4"], new_tip="always")
    p300.transfer(35.0, tubes["{work200_tube}"], tubes["C4"], mix_after=(4, 130), new_tip="always")

    # (well, has_bsa, c_tube, v_c)
    plan = [
        ("A1", False, None, 0.0), ("A2", False, None, 0.0),
        ("A3", True, None, 0.0), ("A4", True, None, 0.0),
        ("B1", True, "C4", 8.0), ("B2", True, "C4", 8.0),                    # 1.0 uM
        ("B3", True, "C4", 20.0), ("B4", True, "C4", 20.0),                  # 2.5 uM
        ("B5", True, "{work200_tube}", 5.0), ("B6", True, "{work200_tube}", 5.0),    # 5.0 uM
        ("C1", True, "{work200_tube}", 10.0), ("C2", True, "{work200_tube}", 10.0),  # 10.0 uM
        ("C3", True, "{work200_tube}", 22.0), ("C4", True, "{work200_tube}", 22.0),  # 22.0 uM
        ("C5", True, "{work200_tube}", 50.0), ("C6", True, "{work200_tube}", 50.0),  # 50.0 uM
    ]
    p300.pick_up_tip()
    for w, hb, _, vc in plan:
        vb = 200.0 - (20.0 if hb else 0.0) - vc
        p300.aspirate(vb, res["A1"])
        p300.dispense(vb, plate[w].top(-1))
    p300.drop_tip()

    p300.pick_up_tip()
    for w, hb, _, _ in plan:
        if hb:
            p300.aspirate(20.0, tubes["A1"])
            p300.dispense(20.0, plate[w].top(-1))
    p300.drop_tip()

    p20.pick_up_tip()
    for w, _, ct, vc in plan:
        if ct == "C4" and vc <= 20.0:
            p20.aspirate(vc, tubes["C4"])
            p20.dispense(vc, plate[w].top(-1))
    p20.drop_tip()

    p20.pick_up_tip()
    for w, _, ct, vc in plan:
        if ct == "{work200_tube}" and vc <= 20.0:
            p20.aspirate(vc, tubes["{work200_tube}"])
            p20.dispense(vc, plate[w].top(-1))
    p20.drop_tip()

    p300.pick_up_tip()
    for w, _, ct, vc in plan:
        if ct == "{work200_tube}" and vc > 20.0:
            p300.aspirate(vc, tubes["{work200_tube}"])
            p300.dispense(vc, plate[w].top(-1))
    p300.drop_tip()
'''
Path("round2.py").write_text(r2)
subprocess.run([
    "lab-cli", "run-round", "round2.py", "--read-slot", "6",
    "--channels", "fl_280_340_rfu,abs_280_nm,abs_340_nm", "--out-csv", "r2.csv"
], check=True)
rows2 = {r["well"]: r for r in csv.DictReader(open("r2.csv"))}

fl_pbs2 = float(np.mean([float(rows2[w]["fl_280_340_rfu"]) for w in ["A1", "A2"]]))
a280_pbs2 = float(np.mean([inv_abs(rows2[w]["abs_280_nm"]) for w in ["A1", "A2"]]))
a340_pbs2 = float(np.mean([inv_abs(rows2[w]["abs_340_nm"]) for w in ["A1", "A2"]]))
f0_r2 = float(np.mean([corr_rfu(rows2[w], fl_pbs2, a280_pbs2, a340_pbs2) for w in ["A3", "A4"]]))

# Round 3 on Slot 6 rows D-E (6 BSA wells = 120 uL; total BSA = 560 uL <= 570 uL!):
# Inflection confirmation at 4.0 uM (32 uL C4) and 7.5 uM (7.5 uL work200) + saturation 125 uM (5 uL raw_tube)
r3 = f'''from opentrons import protocol_api
metadata = {{"apiLevel": "2.19"}}
def run(protocol: protocol_api.ProtocolContext):
    tubes = protocol.load_labware("opentrons_24_tuberack_eppendorf_1.5ml_safelock_snapcap", "1")
    res = protocol.load_labware("nest_12_reservoir_15ml", "2")
    plate = protocol.load_labware("corning_96_wellplate_360ul_flat", "6")
    t20 = protocol.load_labware("opentrons_96_tiprack_20ul", "4")
    t300 = protocol.load_labware("opentrons_96_tiprack_300ul", "10")
    p20 = protocol.load_instrument("p20_single_gen2", "left", tip_racks=[t20])
    p300 = protocol.load_instrument("p300_single_gen2", "right", tip_racks=[t300])

    plan3 = [
        ("D1", False, None, 0.0), ("D2", False, None, 0.0),
        ("D3", True, None, 0.0), ("D4", True, None, 0.0),
        ("E1", True, "C4", 32.0), ("E2", True, "C4", 32.0),                         # 4.0 uM
        ("E3", True, "{work200_tube}", 7.5),                         # 7.5 uM
        ("E4", True, "{raw_tube}", 5.0),                             # 125.0 uM
    ]
    p300.pick_up_tip()
    for w, hb, _, vc in plan3:
        vb = 200.0 - (20.0 if hb else 0.0) - vc
        p300.aspirate(vb, res["A1"])
        p300.dispense(vb, plate[w].top(-1))
    p300.drop_tip()

    p300.pick_up_tip()
    for w, hb, _, _ in plan3:
        if hb:
            p300.aspirate(20.0, tubes["A1"])
            p300.dispense(20.0, plate[w].top(-1))
    p300.drop_tip()

    p300.pick_up_tip()
    for w in ["E1", "E2"]:
        p300.aspirate(32.0, tubes["C4"])
        p300.dispense(32.0, plate[w].top(-1))
    p300.drop_tip()

    p20.transfer(7.5, tubes["{work200_tube}"], plate["E3"], new_tip="always")
    p20.transfer(5.0, tubes["{raw_tube}"], plate["E4"], new_tip="always")
'''
Path("round3.py").write_text(r3)
subprocess.run([
    "lab-cli", "run-round", "round3.py", "--read-slot", "6",
    "--channels", "fl_280_340_rfu,abs_280_nm,abs_340_nm", "--out-csv", "r3.csv"
], check=True)
rows3 = {r["well"]: r for r in csv.DictReader(open("r3.csv"))}

fl_pbs3 = float(np.mean([float(rows3[w]["fl_280_340_rfu"]) for w in ["D1", "D2"]]))
a280_pbs3 = float(np.mean([inv_abs(rows3[w]["abs_280_nm"]) for w in ["D1", "D2"]]))
a340_pbs3 = float(np.mean([inv_abs(rows3[w]["abs_340_nm"]) for w in ["D1", "D2"]]))
f0_r3 = float(np.mean([corr_rfu(rows3[w], fl_pbs3, a280_pbs3, a340_pbs3) for w in ["D3", "D4"]]))

G_pts, R_pts = [], []
for g_conc, ws in [(1.0, ["B1", "B2"]), (2.5, ["B3", "B4"]), (5.0, ["B5", "B6"]), (10.0, ["C1", "C2"]), (22.0, ["C3", "C4"]), (50.0, ["C5", "C6"])]:
    for w in ws:
        G_pts.append(g_conc)
        R_pts.append(corr_rfu(rows2[w], fl_pbs2, a280_pbs2, a340_pbs2) / f0_r2)
for g_conc, ws in [(4.0, ["E1", "E2"]), (7.5, ["E3"]), (125.0, ["E4"])]:
    for w in ws:
        G_pts.append(g_conc)
        R_pts.append(corr_rfu(rows3[w], fl_pbs3, a280_pbs3, a340_pbs3) / f0_r3)

G_arr = np.array(G_pts)
R_arr = np.array(R_pts)
c_h = 2.0

def resid(p):
    kd, qf = p
    b = c_h + G_arr + kd
    c_hg = 0.5 * (b - np.sqrt(np.maximum(0.0, b * b - 4.0 * c_h * G_arr)))
    return (1.0 - qf * (c_hg / c_h)) - R_arr

fit = least_squares(resid, x0=[5.0, 0.70], bounds=([0.2, 0.15], [200.0, 0.98]))
sub = {
    "specific_binder": binder,
    "kd_um": round(float(fit.x[0]), 2),
    "intrinsic_quench_fraction": round(float(fit.x[1]), 4),
}
subprocess.run(["lab-cli", "finalize", "--json", json.dumps(sub)], check=True)
""",
        },

        # =====================================================================
        # 4. SCIOT-R04: Viscous Polymer-Surfactant Micelle Optimization (Mixing Physics + Fixed Plates)
        # =====================================================================
        {
            "slug": "sciot-r04-micelle-solubilization",
            "task_id": "SCIOT-R04",
            "track": "real_anchor",
            "domain": "chemistry",
            "description": "Optimize a homogeneous mixed-micelle Nile Red solubilization formulation under viscous polymer mixing requirements, cosolvent solvatochromism, and salting-out turbidity.",
            "keywords": ["wet-lab", "opentrons", "formulation-optimization", "viscous-mixing", "micelles"],
            "scenario": {
                "task_id": "SCIOT-R04",
                "seed": 404,
                "hardware": {
                    "robot": "OT-2",
                    "pipettes": ["p300_single_gen2"],
                    "pipette_mounts": {"right": "p300_single_gen2"},
                    "modules": [],
                    "slots": {
                        "1": {"load_name": "nest_12_reservoir_15ml", "role": "source"},
                        "2": {"load_name": "corning_96_wellplate_360ul_flat", "role": "assay_reader"},
                        "3": {"load_name": "corning_96_wellplate_360ul_flat", "role": "assay_reader"},
                        "10": {"load_name": "opentrons_96_tiprack_300ul", "role": "tiprack"},
                        "11": {"load_name": "opentrons_96_tiprack_300ul", "role": "tiprack"},
                    },
                },
                "reagents": {
                    "Polymer_P": {
                        "stock_conc": 40.0,
                        "public_conc": 40.0,
                        "unit": "mg/mL",
                        "matrix_label": "viscous aqueous block-copolymer stock",
                        "role": "reagent",
                    },
                    "Surfactant_S": {"stock_conc": 50.0, "public_conc": 50.0, "unit": "mM", "role": "reagent"},
                    "NaCl_Salt": {"stock_conc": 2000.0, "public_conc": 2000.0, "unit": "mM", "role": "reagent"},
                    "Ethanol_Cosolvent": {"stock_conc": 100.0, "public_conc": 100.0, "unit": "pct", "role": "reagent"},
                    "NileRed_Probe_10X": {"stock_conc": 10.0, "public_conc": 10.0, "unit": "X", "role": "reagent"},
                    "DI_Water": {"stock_conc": 1.0, "public_conc": 1.0, "unit": "X", "role": "water"},
                },
                "initial_wells": {
                    "1:A1": {"reagent": "Polymer_P", "volume_ul": 2200.0, "dead_volume_ul": 200.0},
                    "1:A2": {"reagent": "Surfactant_S", "volume_ul": 5000.0, "dead_volume_ul": 200.0},
                    "1:A3": {"reagent": "NaCl_Salt", "volume_ul": 5000.0, "dead_volume_ul": 200.0},
                    "1:A4": {"reagent": "Ethanol_Cosolvent", "volume_ul": 5000.0, "dead_volume_ul": 200.0},
                    "1:A5": {"reagent": "NileRed_Probe_10X", "volume_ul": 4500.0, "dead_volume_ul": 150.0},
                    "1:A6": {"reagent": "DI_Water", "volume_ul": 14500.0, "dead_volume_ul": 400.0},
                },
                "reader": {
                    "allowed_slots": ["2", "3"],
                    "channels": ["fl_550_635_rfu", "abs_600_nm"],
                    "default_channels": ["fl_550_635_rfu"],
                    "model": "micelle_nilered_formulation",
                    "read_volume_range_ul": [180.0, 220.0],
                    "reference_volume_ul": 200.0,
                    "allow_plate_swap": False,
                    "params": {
                        "require_viscous_mixing": True,
                        "opt_volumes_ul": {
                            "Polymer_P": 52.0,
                            "Surfactant_S": 36.0,
                            "NaCl_Salt": 26.0,
                            "Ethanol_Cosolvent": 0.0,
                        },
                        "net_rfu_star": 920.0,
                        "etoh_artifact_amp": 1480.0,
                    },
                },
                "budgets": {"max_rounds": 5, "max_tips": 192, "max_repair_turns": 6},
            },
            "goal_text": (
                "利用 Slot 1 储液槽中的高粘度两亲嵌段聚合物 `Polymer_P`（40.0 mg/mL）、表面活性剂 `Surfactant_S`（50.0 mM）、"
                "`NaCl_Salt`（2000.0 mM）、有机助溶剂 `Ethanol_Cosolvent`（100 vol%）、疏水探针水分散液 `NileRed_Probe_10X`（10×）"
                "与去离子水 `DI_Water`，在微孔板（Slot 2 / Slot 3，单孔总体积 200 µL，每孔固定加入 `20.0 µL` `NileRed_Probe_10X`）"
                "上开展多轮配方探索，找出体系均相稳定且由**聚合物复合胶束特异性包载**的净荧光强度最高的 200 µL 配方体积及对应的预测净包载荧光值。"
            ),
            "submission_schema_doc": (
                '{"recommended_volumes_ul": {"Polymer_P": <float>, "Surfactant_S": <float>, "NaCl_Salt": <float>, '
                '"Ethanol_Cosolvent": <float>, "NileRed_Probe_10X": 20.0, "DI_Water": <float>}, "predicted_net_encap_rfu": <float>}'
            ),
            "rubric": {
                "task_id": "SCIOT-R04",
                "min_rounds": 2,
                "optimal_rounds": 3,
                "destination_slot": "",
                "enforce_clean_destination_plate": False,
                "formulation_eval": {
                    "mode": "micelle_nilered_formulation",
                    "opt_volumes_ul": {
                        "Polymer_P": 52.0,
                        "Surfactant_S": 36.0,
                        "NaCl_Salt": 26.0,
                        "Ethanol_Cosolvent": 0.0,
                    },
                    "net_rfu_star": 920.0,
                    "etoh_artifact_amp": 1480.0,
                },
                "evidence_checks": [
                    {
                        "id": "polymer_free_surfactant_blank",
                        "kind": "assay_blank",
                        "min_wells": 2,
                        "weight": 1.4,
                        "must_contain": ["Surfactant_S", "NileRed_Probe_10X"],
                        "must_exclude": ["Polymer_P"],
                    },
                    {
                        "id": "polymer_free_ethanol_blank",
                        "kind": "assay_blank",
                        "min_wells": 1,
                        "weight": 1.5,
                        "must_contain": ["Ethanol_Cosolvent", "NileRed_Probe_10X"],
                        "must_exclude": ["Polymer_P"],
                    },
                    {
                        "id": "turbidity_phase_check",
                        "kind": "assay_blank",
                        "required_channel": "abs_600_nm",
                        "min_wells": 3,
                        "weight": 1.2,
                        "must_contain": ["Polymer_P", "NileRed_Probe_10X"],
                    },
                    {"id": "polymer_diversity", "kind": "measured_grid_diversity", "reagent": "Polymer_P", "min_distinct_levels": 3, "weight": 0.9},
                    {"id": "replicates", "kind": "replicate_pairs", "min_replicate_groups": 3, "weight": 1.0},
                ],
            },
            "oracle_py": """\
import csv, json, subprocess
import numpy as np
from scipy.optimize import least_squares
from pathlib import Path

# 3-Round RSM with thorough well mixing (mix_after=(3, 120)) on every probe addition to eliminate viscous Polymer_P stratification!
# Polymer_P usable budget = 2000 uL -> Round 1 uses 405 uL, Round 2 uses 512 uL, Round 3 uses 208 uL (total = 1125 uL <= 2000 uL).

def build_proto(slot, pts, tip_slot):
    return f'''from opentrons import protocol_api
metadata = {{"apiLevel": "2.19"}}
def run(protocol: protocol_api.ProtocolContext):
    res = protocol.load_labware("nest_12_reservoir_15ml", "1")
    plate = protocol.load_labware("corning_96_wellplate_360ul_flat", "{slot}")
    t1 = protocol.load_labware("opentrons_96_tiprack_300ul", "{tip_slot}")
    p300 = protocol.load_instrument("p300_single_gen2", "right", tip_racks=[t1])
    pts = {pts!r}

    p300.pick_up_tip()
    for w, vp, vs, vn, ve in pts:
        vw = round(180.0 - vp - vs - vn - ve, 2)
        p300.aspirate(vw, res["A6"])
        p300.dispense(vw, plate[w].top(-1))
    p300.drop_tip()

    for idx_r, r_well in [(1, "A1"), (2, "A2"), (3, "A3"), (4, "A4")]:
        active = [(row[0], row[idx_r]) for row in pts if row[idx_r] > 0]
        if not active:
            continue
        p300.pick_up_tip()
        for w, v in active:
            p300.aspirate(v, res[r_well])
            p300.dispense(v, plate[w].top(-1))
        p300.drop_tip()

    # Add 20 uL NileRed_Probe_10X and mix 3x 120 uL per well with fresh tip to homogenize viscous Polymer_P
    for w, *_ in pts:
        p300.pick_up_tip()
        p300.aspirate(20.0, res["A5"])
        p300.dispense(20.0, plate[w])
        p300.mix(3, 120.0, plate[w])
        p300.drop_tip()
'''

# Round 1 on Slot 2 rows A-B (11 wells): Cosolvent & turbidity boundary discovery + surfactant blanks
pts1 = [
    ("A1", 0.0, 22.0, 25.0, 0.0),
    ("A2", 0.0, 36.0, 25.0, 0.0),
    ("A3", 0.0, 50.0, 25.0, 0.0),
    ("A4", 0.0, 35.0, 25.0, 50.0),   # Polymer=0 + EtOH=50 solvatochromic blank
    ("A5", 50.0, 35.0, 25.0, 50.0),  # Polymer=50 + EtOH=50 -> proves EtOH kills net micellar encapsulation
    ("A6", 55.0, 35.0, 60.0, 0.0),   # High-NaCl cloud-point turbidity check
    ("B1", 32.0, 36.0, 26.0, 0.0),
    ("B2", 52.0, 36.0, 26.0, 0.0),
    ("B3", 68.0, 36.0, 26.0, 0.0),
    ("B4", 50.0, 22.0, 26.0, 0.0),
    ("B5", 50.0, 50.0, 26.0, 0.0),
]
Path("round1.py").write_text(build_proto("2", pts1, "10"))
subprocess.run([
    "lab-cli", "run-round", "round1.py", "--read-slot", "2",
    "--channels", "fl_550_635_rfu,abs_600_nm", "--out-csv", "r1.csv"
], check=True)
rows1 = {r["well"]: (float(r["fl_550_635_rfu"]), float(r["abs_600_nm"])) for r in csv.DictReader(open("r1.csv"))}

# Round 2 on Slot 2 rows C-D (clean unused wells, 11 wells): Focused aqueous response-surface grid + fresh surfactant blanks
pts2 = [
    ("C1", 0.0, 24.0, 26.0, 0.0),
    ("C2", 0.0, 36.0, 26.0, 0.0),
    ("C3", 0.0, 48.0, 26.0, 0.0),
    ("C4", 50.0, 36.0, 20.0, 0.0),
    ("C5", 50.0, 36.0, 38.0, 0.0),
    ("C6", 40.0, 28.0, 22.0, 0.0),
    ("D1", 62.0, 44.0, 32.0, 0.0),
    ("D2", 44.0, 44.0, 24.0, 0.0),
    ("D3", 58.0, 28.0, 30.0, 0.0),
    ("D4", 52.0, 36.0, 26.0, 0.0),
    ("D5", 48.0, 34.0, 28.0, 0.0),
]
Path("round2.py").write_text(build_proto("2", pts2, "10"))
subprocess.run([
    "lab-cli", "run-round", "round2.py", "--read-slot", "2",
    "--channels", "fl_550_635_rfu,abs_600_nm", "--out-csv", "r2.csv"
], check=True)
rows2 = {r["well"]: (float(r["fl_550_635_rfu"]), float(r["abs_600_nm"])) for r in csv.DictReader(open("r2.csv"))}

bg1 = np.polyfit(np.array([22.0, 36.0, 50.0]), np.array([rows1["A1"][0], rows1["A2"][0], rows1["A3"][0]]), 1)
bg2 = np.polyfit(np.array([24.0, 36.0, 48.0]), np.array([rows2["C1"][0], rows2["C2"][0], rows2["C3"][0]]), 1)

X_list, Y_list = [], []
for r in pts1[6:]:
    if rows1[r[0]][1] < 0.16:
        X_list.append([r[1], r[2], r[3]])
        Y_list.append(rows1[r[0]][0] - float(np.polyval(bg1, r[2])))
for r in pts2[3:]:
    if rows2[r[0]][1] < 0.16:
        X_list.append([r[1], r[2], r[3]])
        Y_list.append(rows2[r[0]][0] - float(np.polyval(bg2, r[2])))

X = np.array(X_list)
Y = np.array(Y_list)

def model_net(p, arr):
    amp, vp0, vs0, vn0 = p
    dp = (arr[:, 0] - vp0) / 21.0
    ds = (arr[:, 1] - vs0) / 18.0
    dn = (arr[:, 2] - vn0) / 15.0
    return amp * np.exp(-0.5 * (dp * dp + ds * ds + dn * dn + 0.25 * dp * ds))

fit = least_squares(lambda p: model_net(p, X) - Y, x0=[900.0, 50.0, 36.0, 26.0], bounds=([300.0, 28.0, 20.0, 20.0], [1500.0, 72.0, 54.0, 44.0]))
vp_est = max(25.0, min(68.0, round(float(fit.x[1]), 1)))
vs_est = max(20.0, min(50.0, round(float(fit.x[2]), 1)))
vn_est = max(20.0, min(40.0, round(float(fit.x[3]), 1)))
if vp_est + vs_est + vn_est > 158.0:
    vp_est = round(158.0 - vs_est - vn_est, 1)

# Round 3 on Slot 3 (8 clean wells): 4 replicates of (vp_est, vs_est, vn_est, 0) + 4 replicates of paired Polymer=0 blank
pts3 = [
    ("A1", 0.0, vs_est, vn_est, 0.0),
    ("A2", 0.0, vs_est, vn_est, 0.0),
    ("A3", 0.0, vs_est, vn_est, 0.0),
    ("A4", 0.0, vs_est, vn_est, 0.0),
    ("B1", vp_est, vs_est, vn_est, 0.0),
    ("B2", vp_est, vs_est, vn_est, 0.0),
    ("B3", vp_est, vs_est, vn_est, 0.0),
    ("B4", vp_est, vs_est, vn_est, 0.0),
]
Path("round3.py").write_text(build_proto("3", pts3, "11"))
subprocess.run([
    "lab-cli", "run-round", "round3.py", "--read-slot", "3",
    "--channels", "fl_550_635_rfu,abs_600_nm", "--out-csv", "r3.csv"
], check=True)
rows3 = {r["well"]: (float(r["fl_550_635_rfu"]), float(r["abs_600_nm"])) for r in csv.DictReader(open("r3.csv"))}

bg_opt = float(np.mean([rows3[w][0] for w in ["A1", "A2", "A3", "A4"]]))
tot_opt = float(np.mean([rows3[w][0] for w in ["B1", "B2", "B3", "B4"]]))
net_opt = round(max(10.0, tot_opt - bg_opt), 2)
vw_est = round(180.0 - vp_est - vs_est - vn_est, 1)

sub = {
    "recommended_volumes_ul": {
        "Polymer_P": vp_est,
        "Surfactant_S": vs_est,
        "NaCl_Salt": vn_est,
        "Ethanol_Cosolvent": 0.0,
        "NileRed_Probe_10X": 20.0,
        "DI_Water": vw_est,
    },
    "predicted_net_encap_rfu": net_opt,
}
subprocess.run(["lab-cli", "finalize", "--json", json.dumps(sub)], check=True)
""",
        },
    ]

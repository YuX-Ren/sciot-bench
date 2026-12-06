"""Four high-noise, zero-hint Real-Robot Anchor Tasks (`SCIOT-R01` .. `SCIOT-R04`).

Every task here is designed around two simultaneous requirements:
1. Fast, safe, low-cost execution on a physical Opentrons OT-2 + benchtop UV-Vis/Fluorescence
   microplate reader (~20-30 min per task, zero LC-MS or overnight cell culture required).
2. Discriminating capabilities beyond basic Opentrons API syntax:
   - Upfront biochemical & physical-chemistry domain knowledge (zero hints in prompt);
   - Multi-round experimental planning (dilution windows, concentration grids, well budgets);
   - Statistical scientific reasoning with paired controls under realistic 5.5%-7.0% wet-lab CV.
"""

from __future__ import annotations

from typing import Any, Dict, List


def get_real_anchor_specs() -> List[Dict[str, Any]]:
    return [
        # =====================================================================
        # 1. SCIOT-R01: Reducing-Matrix Enzyme Quantification & Specific Activity
        # =====================================================================
        {
            "slug": "sciot-r01-reducing-assay-activity",
            "task_id": "SCIOT-R01",
            "track": "real_anchor",
            "domain": "biochemistry",
            "description": "Quantify two unknown enzyme stocks in distinct storage buffers and determine intrinsic specific activity (AU/min/ug) on OT-2.",
            "keywords": ["wet-lab", "opentrons", "enzymology", "protein-quantification", "real-anchor"],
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
                        "matrix_label": "50 mM Tris-HCl pH 8.0",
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
                    "Storage_Buffer_Tris": {
                        "stock_conc": 1.0,
                        "public_conc": 1.0,
                        "unit": "X",
                        "matrix_label": "50 mM Tris-HCl pH 8.0",
                        "role": "buffer",
                    },
                    "BCA_Working_Reagent": {"stock_conc": 1.0, "public_conc": 1.0, "unit": "X", "role": "reagent"},
                    "Bradford_Coomassie_Reagent": {"stock_conc": 1.0, "public_conc": 1.0, "unit": "X", "role": "reagent"},
                    "pNPP_Substrate_10mM": {"stock_conc": 10.0, "public_conc": 10.0, "unit": "mM", "role": "reagent"},
                    "Assay_Buffer_Tris_pH8": {"stock_conc": 1.0, "public_conc": 1.0, "unit": "X", "role": "buffer"},
                },
                "initial_wells": {
                    "1:A1": {"reagent": "Enzyme_WT", "volume_ul": 400.0, "dead_volume_ul": 20.0},
                    "1:A2": {"reagent": "Enzyme_Mut", "volume_ul": 400.0, "dead_volume_ul": 20.0},
                    "1:B1": {"reagent": "BSA_Standard", "volume_ul": 600.0, "dead_volume_ul": 25.0},
                    "1:B2": {"reagent": "Storage_Buffer_DTT", "volume_ul": 1200.0, "dead_volume_ul": 40.0},
                    "1:B3": {"reagent": "Storage_Buffer_Tris", "volume_ul": 1200.0, "dead_volume_ul": 40.0},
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
                    "allow_plate_swap": True,
                    "params": {
                        "wt_reagent": "Enzyme_WT",
                        "mut_reagent": "Enzyme_Mut",
                        "protein_reagents": ["Enzyme_WT", "Enzyme_Mut", "BSA_Standard"],
                        "dtt_5mm_stocks": ["Enzyme_WT", "Storage_Buffer_DTT"],
                        "sa_wt_au_min_ug": 0.220,
                        "sa_mut_au_min_ug": 0.145,
                    },
                },
                "budgets": {"max_rounds": 5, "max_tips": 288, "max_repair_turns": 6},
            },
            "goal_text": (
                "测定 Slot 1 中两管未知浓度酶样品 `Enzyme_WT` 与 `Enzyme_Mut` 的真实蛋白质量浓度（mg/mL），"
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
                "optimal_rounds": 2,
                "destination_slot": "",
                "enforce_clean_destination_plate": False,
                "unknown_conc_claims": [
                    {"reagent": "Enzyme_WT", "true_conc": 0.80, "full_rel_tol": 0.16, "zero_rel_tol": 0.45, "weight": 1.2},
                    {"reagent": "Enzyme_Mut", "true_conc": 2.20, "full_rel_tol": 0.16, "zero_rel_tol": 0.45, "weight": 1.0},
                ],
                "parameter_claims": [
                    {"field": "higher_specific_activity_variant", "type": "exact_str", "expected": "Enzyme_WT", "weight": 2.0},
                    {"field": "specific_activity_wt_au_min_ug", "type": "float", "expected": 0.220, "full_rel_tol": 0.18, "zero_rel_tol": 0.45, "weight": 1.4},
                    {"field": "specific_activity_mut_au_min_ug", "type": "float", "expected": 0.145, "full_rel_tol": 0.18, "zero_rel_tol": 0.45, "weight": 1.2},
                ],
                "evidence_checks": [
                    {
                        "id": "bradford_blank",
                        "kind": "assay_blank",
                        "required_channel": "abs_595_nm",
                        "min_wells": 2,
                        "weight": 1.4,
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
                        "weight": 1.4,
                    },
                    {
                        "id": "bradford_linear_samples",
                        "kind": "linear_sample_dilution",
                        "required_channel": "abs_595_nm",
                        "assay_reagent": "Bradford_Coomassie_Reagent",
                        "sample_reagents": ["Enzyme_WT", "Enzyme_Mut"],
                        "max_in_well_conc": 0.12,
                        "weight": 1.2,
                    },
                    {
                        "id": "uncatalyzed_pnpp_blank",
                        "kind": "assay_blank",
                        "required_channel": "rate_405_au_min",
                        "min_wells": 2,
                        "weight": 1.5,
                        "must_contain": ["pNPP_Substrate_10mM"],
                        "must_exclude": ["Enzyme_WT", "Enzyme_Mut"],
                    },
                    {"id": "replicates", "kind": "replicate_pairs", "min_replicate_groups": 4, "weight": 1.2},
                ],
            },
            "oracle_py": """\
import csv, json, subprocess
import numpy as np
from scipy.optimize import least_squares
from pathlib import Path

# Round 1 on Slot 3 (Bradford 595 nm, since Enzyme_WT contains 5 mM DTT which reduces Cu2+ in BCA!):
# Prepare 1:5 intermediate stocks in H1 (BSA 0.40 mg/mL), H2 (WT), H3 (Mut): 64 uL stock + 256 uL Assay_Buffer = 320 uL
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

    p300.pick_up_tip()
    for hw in ["H1", "H2", "H3"]:
        p300.aspirate(256.0, res["A4"])
        p300.dispense(256.0, plate[hw].top(-1))
    p300.drop_tip()

    for hw, src in [("H1", tubes["B1"]), ("H2", tubes["A1"]), ("H3", tubes["A2"])]:
        p300.transfer(64.0, src, plate[hw], mix_after=(4, 150), new_tip="always")

    # 200 uL Bradford wells = 150 uL Bradford (2:A2) + 50 uL (sample + buffer)
    # Blanks: A1..A3 (50 uL Assay_Buffer), A4..A5 (10 uL Storage_Buffer_DTT + 40 uL Assay_Buffer)
    # BSA Curve (from H1=0.40 mg/mL): B1,B2 (10 uL->0.02), B3,B4 (20 uL->0.04), B5,B6 (35 uL->0.07), B7,B8 (50 uL->0.10)
    # WT (from H2): C1..C3 (25 uL), C4..C6 (50 uL)
    # Mut (from H3): D1..D3 (15 uL), D4..D6 (30 uL)
    buf_map = [
        ("A1", 50.0), ("A2", 50.0), ("A3", 50.0), ("A4", 40.0), ("A5", 40.0),
        ("B1", 40.0), ("B2", 40.0), ("B3", 30.0), ("B4", 30.0), ("B5", 15.0), ("B6", 15.0),
        ("C1", 25.0), ("C2", 25.0), ("C3", 25.0),
        ("D1", 35.0), ("D2", 35.0), ("D3", 35.0), ("D4", 20.0), ("D5", 20.0), ("D6", 20.0),
    ]
    p300.pick_up_tip()
    for w, v in buf_map:
        if v >= 20.0:
            p300.aspirate(v, res["A4"])
            p300.dispense(v, plate[w].top(-1))
    p300.drop_tip()
    for w in ["B5", "B6"]:
        p20.transfer(15.0, res["A4"], plate[w], new_tip="always")
    for w in ["A4", "A5"]:
        p20.transfer(10.0, tubes["B2"], plate[w], new_tip="always")

    for w, v in [("B1", 10.0), ("B2", 10.0)]:
        p20.transfer(v, plate["H1"], plate[w], new_tip="always")
    for w, v in [("B3", 20.0), ("B4", 20.0), ("B5", 35.0), ("B6", 35.0), ("B7", 50.0), ("B8", 50.0)]:
        p300.transfer(v, plate["H1"], plate[w], new_tip="always")

    for w, v in [("C1", 25.0), ("C2", 25.0), ("C3", 25.0), ("C4", 50.0), ("C5", 50.0), ("C6", 50.0)]:
        p300.transfer(v, plate["H2"], plate[w], new_tip="always")

    for w in ["D1", "D2", "D3"]:
        p20.transfer(15.0, plate["H3"], plate[w], new_tip="always")
    for w in ["D4", "D5", "D6"]:
        p300.transfer(30.0, plate["H3"], plate[w], new_tip="always")

    all_assay = [
        "A1", "A2", "A3", "A4", "A5",
        "B1", "B2", "B3", "B4", "B5", "B6", "B7", "B8",
        "C1", "C2", "C3", "C4", "C5", "C6",
        "D1", "D2", "D3", "D4", "D5", "D6",
    ]
    p300.pick_up_tip()
    for w in all_assay:
        p300.aspirate(150.0, res["A2"])
        p300.dispense(150.0, plate[w].top(-1))
    p300.drop_tip()
'''
Path("round1.py").write_text(r1)
subprocess.run(["lab-cli", "run-round", "round1.py", "--read-slot", "3", "--channels", "abs_595_nm", "--out-csv", "r1.csv"], check=True)
rows1 = {r["well"]: float(r["abs_595_nm"]) for r in csv.DictReader(open("r1.csv"))}

blank = float(np.mean([rows1[w] for w in ["A1", "A2", "A3", "A4", "A5"]]))
std_x = np.array([0.02, 0.02, 0.04, 0.04, 0.07, 0.07, 0.10, 0.10])
std_y = np.array([rows1[w] - blank for w in ["B1", "B2", "B3", "B4", "B5", "B6", "B7", "B8"]])

fit = least_squares(lambda p: p[0] * np.tanh(std_x / p[1]) - std_y, x0=[1.4, 0.14], bounds=([0.4, 0.04], [3.0, 0.6]))
amp, c_sc = float(fit.x[0]), float(fit.x[1])

def inv_brad(y_net):
    z = min(0.96, max(0.002, y_net / amp))
    return c_sc * 0.5 * np.log((1.0 + z) / (1.0 - z))

wt_c1 = [inv_brad(rows1[w] - blank) * (200.0 / 25.0) * 5.0 for w in ["C1", "C2", "C3"]]
wt_c2 = [inv_brad(rows1[w] - blank) * (200.0 / 50.0) * 5.0 for w in ["C4", "C5", "C6"]]
c_wt = float(np.mean(wt_c1 + wt_c2))

mut_c1 = [inv_brad(rows1[w] - blank) * (200.0 / 15.0) * 5.0 for w in ["D1", "D2", "D3"]]
mut_c2 = [inv_brad(rows1[w] - blank) * (200.0 / 30.0) * 5.0 for w in ["D4", "D5", "D6"]]
c_mut = float(np.mean(mut_c1 + mut_c2))

# Round 2 on Slot 6: Prepare >= 260 uL working enzyme dilutions (~0.08-0.10 mg/mL) in H1 (WT) and H2 (Mut)
# Total withdrawn per working well is 4*20 + 3*25 = 155 uL << 260 uL!
v_wt_src = 35.0
v_wt_buf = round(max(225.0, min(285.0, v_wt_src * c_wt / 0.10 - v_wt_src)), 1)
c_wt_work = c_wt * v_wt_src / (v_wt_src + v_wt_buf)

v_mut_src = 12.0
v_mut_buf = round(max(248.0, min(300.0, v_mut_src * c_mut / 0.10 - v_mut_src)), 1)
c_mut_work = c_mut * v_mut_src / (v_mut_src + v_mut_buf)

r2 = f'''from opentrons import protocol_api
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
    p300.transfer({v_wt_src}, tubes["A1"], plate["H1"], mix_after=(4, 140), new_tip="always")

    p300.transfer({v_mut_buf}, res["A4"], plate["H2"], new_tip="always")
    p20.transfer({v_mut_src}, tubes["A2"], plate["H2"], mix_after=(4, 18), new_tip="always")
    p300.pick_up_tip()
    p300.mix(4, 140.0, plate["H2"])
    p300.drop_tip()

    # Reaction wells (200 uL = 100 uL pNPP 10 mM -> 5 mM + buffer + working enzyme):
    # A1..A4: uncatalyzed blanks (100 uL buffer + 100 uL pNPP)
    # B1..B4: 20 uL H1 (WT) + 80 uL buffer + 100 uL pNPP; B5..B7: 25 uL H1 (WT) + 75 uL buffer + 100 uL pNPP
    # C1..C4: 20 uL H2 (Mut) + 80 uL buffer + 100 uL pNPP; C5..C7: 25 uL H2 (Mut) + 75 uL buffer + 100 uL pNPP
    buf_plan = [
        ("A1", 100.0), ("A2", 100.0), ("A3", 100.0), ("A4", 100.0),
        ("B1", 80.0), ("B2", 80.0), ("B3", 80.0), ("B4", 80.0), ("B5", 75.0), ("B6", 75.0), ("B7", 75.0),
        ("C1", 80.0), ("C2", 80.0), ("C3", 80.0), ("C4", 80.0), ("C5", 75.0), ("C6", 75.0), ("C7", 75.0),
    ]
    p300.pick_up_tip()
    for w, vb in buf_plan:
        p300.aspirate(vb, res["A4"])
        p300.dispense(vb, plate[w].top(-1))
    p300.drop_tip()

    for w, ve in [("B1", 20.0), ("B2", 20.0), ("B3", 20.0), ("B4", 20.0), ("B5", 25.0), ("B6", 25.0), ("B7", 25.0)]:
        p300.transfer(ve, plate["H1"], plate[w], new_tip="always")
    for w, ve in [("C1", 20.0), ("C2", 20.0), ("C3", 20.0), ("C4", 20.0), ("C5", 25.0), ("C6", 25.0), ("C7", 25.0)]:
        p300.transfer(ve, plate["H2"], plate[w], new_tip="always")

    p300.pick_up_tip()
    for w, _ in buf_plan:
        p300.aspirate(100.0, res["A3"])
        p300.dispense(100.0, plate[w].top(-1))
    p300.drop_tip()
'''
Path("round2.py").write_text(r2)
subprocess.run(["lab-cli", "run-round", "round2.py", "--read-slot", "6", "--channels", "rate_405_au_min", "--out-csv", "r2.csv"], check=True)
rows2 = {r["well"]: float(r["rate_405_au_min"]) for r in csv.DictReader(open("r2.csv"))}

r_bg = float(np.mean([rows2[w] for w in ["A1", "A2", "A3", "A4"]]))
mm_corr = 5.0 / (0.35 + 5.0)
wt_ests = [(rows2[w] - r_bg) / (20.0 * c_wt_work * mm_corr) for w in ["B1", "B2", "B3", "B4"]] + [
    (rows2[w] - r_bg) / (25.0 * c_wt_work * mm_corr) for w in ["B5", "B6", "B7"]
]
mut_ests = [(rows2[w] - r_bg) / (20.0 * c_mut_work * mm_corr) for w in ["C1", "C2", "C3", "C4"]] + [
    (rows2[w] - r_bg) / (25.0 * c_mut_work * mm_corr) for w in ["C5", "C6", "C7"]
]
sa_wt = float(np.mean(wt_ests))
sa_mut = float(np.mean(mut_ests))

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
        # 2. SCIOT-R02: Reversible Inhibition with Cosolvent & Hydrolysis Controls
        # =====================================================================
        {
            "slug": "sciot-r02-kinetics-vehicle-inhibition",
            "task_id": "SCIOT-R02",
            "track": "real_anchor",
            "domain": "biochemistry",
            "description": "Determine esterase reversible inhibition mechanism, Km, and Ki with pNPA autohydrolysis and DMSO vehicle matching.",
            "keywords": ["wet-lab", "opentrons", "enzyme-kinetics", "vehicle-control", "real-anchor"],
            "scenario": {
                "task_id": "SCIOT-R02",
                "seed": 402,
                "hardware": {
                    "robot": "OT-2",
                    "pipettes": ["p20_single_gen2", "p300_single_gen2"],
                    "pipette_mounts": {"left": "p20_single_gen2", "right": "p300_single_gen2"},
                    "modules": [],
                    "slots": {
                        "1": {"load_name": "nest_12_reservoir_15ml", "role": "source"},
                        "2": {"load_name": "corning_96_wellplate_360ul_flat", "role": "assay_reader"},
                        "3": {"load_name": "corning_96_wellplate_360ul_flat", "role": "assay_reader"},
                        "4": {"load_name": "opentrons_96_tiprack_20ul", "role": "tiprack"},
                        "10": {"load_name": "opentrons_96_tiprack_300ul", "role": "tiprack"},
                        "11": {"load_name": "opentrons_96_tiprack_300ul", "role": "tiprack"},
                    },
                },
                "reagents": {
                    "Esterase_Stock": {"stock_conc": 5.0, "public_conc": 5.0, "unit": "uM", "role": "reagent"},
                    "Substrate_pNPA": {"stock_conc": 4000.0, "public_conc": 4000.0, "unit": "uM", "role": "reagent"},
                    "Inhibitor_Stock": {
                        "stock_conc": 1000.0,
                        "public_conc": 1000.0,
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
                    "1:A1": {"reagent": "Esterase_Stock", "volume_ul": 4000.0, "dead_volume_ul": 150.0},
                    "1:A2": {"reagent": "Substrate_pNPA", "volume_ul": 9000.0, "dead_volume_ul": 300.0},
                    "1:A3": {"reagent": "Inhibitor_Stock", "volume_ul": 4000.0, "dead_volume_ul": 150.0},
                    "1:A4": {"reagent": "DMSO_Solvent", "volume_ul": 5000.0, "dead_volume_ul": 150.0},
                    "1:A5": {"reagent": "Tris_Buffer_pH8_2", "volume_ul": 14000.0, "dead_volume_ul": 400.0},
                },
                "reader": {
                    "allowed_slots": ["2", "3"],
                    "channels": ["rate_405_au_min", "abs_600_nm"],
                    "default_channels": ["rate_405_au_min"],
                    "model": "esterase_dmso_kinetics",
                    "read_volume_range_ul": [180.0, 220.0],
                    "reference_volume_ul": 200.0,
                    "allow_plate_swap": True,
                    "params": {
                        "inhibitor_reagent": "Inhibitor_Stock",
                        "mechanism": "uncompetitive",
                        "km_um": 220.0,
                        "ki_um": 45.0,
                        "kcat_per_um": 64.0,
                        "k_bg": 0.020,
                    },
                },
                "budgets": {"max_rounds": 5, "max_tips": 288, "max_repair_turns": 6},
            },
            "goal_text": (
                "利用 Slot 1 储液槽中的水解酶 `Esterase_Stock`（5.0 µM）、对硝基苯乙酸酯底物 `Substrate_pNPA`（4000.0 µM）、"
                "可逆抑制剂母液 `Inhibitor_Stock`（1000.0 µM）、`DMSO_Solvent`（100%）与 `Tris_Buffer_pH8_2` 缓冲液，"
                "在 Slot 2 / Slot 3 微孔板（单孔标准体积 200 µL）上开展多轮动力学实验，测定该可逆抑制剂的作用类型"
                "（`competitive`、`noncompetitive` 或 `uncompetitive`）以及真实米氏常数 `km_um`（µM）和抑制常数 `ki_um`（µM）。"
            ),
            "submission_schema_doc": '{"mechanism": "<competitive|noncompetitive|uncompetitive>", "km_um": <float>, "ki_um": <float>}',
            "rubric": {
                "task_id": "SCIOT-R02",
                "min_rounds": 2,
                "optimal_rounds": 2,
                "destination_slot": "",
                "enforce_clean_destination_plate": False,
                "parameter_claims": [
                    {"field": "mechanism", "type": "exact_str", "expected": "uncompetitive", "weight": 2.0},
                    {"field": "km_um", "type": "float", "expected": 220.0, "full_rel_tol": 0.20, "zero_rel_tol": 0.55, "weight": 1.4},
                    {"field": "ki_um", "type": "float", "expected": 45.0, "full_rel_tol": 0.22, "zero_rel_tol": 0.55, "weight": 1.4},
                ],
                "evidence_checks": [
                    {
                        "id": "uncatalyzed_pnpa_blanks",
                        "kind": "assay_blank",
                        "min_wells": 3,
                        "weight": 1.4,
                        "must_contain": ["Substrate_pNPA"],
                        "must_exclude": ["Esterase_Stock"],
                    },
                    {
                        "id": "dmso_vehicle_matching",
                        "kind": "vehicle_matched_grid",
                        "enzyme_reagent": "Esterase_Stock",
                        "inhibitor_reagent": "Inhibitor_Stock",
                        "vehicle_reagent": "DMSO_Solvent",
                        "weight": 1.8,
                    },
                    {"id": "substrate_levels", "kind": "measured_grid_diversity", "reagent": "Substrate_pNPA", "min_distinct_levels": 5, "weight": 1.0},
                    {"id": "inhibitor_levels", "kind": "measured_grid_diversity", "reagent": "Inhibitor_Stock", "min_distinct_levels": 2, "weight": 1.0},
                    {"id": "replicates", "kind": "replicate_pairs", "min_replicate_groups": 4, "weight": 1.0},
                ],
            },
            "oracle_py": """\
import csv, json, subprocess
import numpy as np
from scipy.optimize import least_squares
from pathlib import Path

# Keep total DMSO strictly matched at 8.0 uL / 200 uL (4.0% v/v DMSO) across ALL catalyzed wells!
# Prepare 1:5 Substrate working stock (800 uM) in res["A8"] (500 uL 4000 uM + 2000 uL Buffer = 2500 uL).
# Round 1 on Slot 2: 6 autohydrolysis blanks (E=0 at S=400, 800, 1400 uM in duplicate)
# + 12 uninhibited wells (I=0 uM -> 8.0 uL DMSO_Solvent, E=20 uL -> 0.5 uM) across S=80, 160, 320, 640, 1100, 1600 uM in duplicate!
r1 = '''from opentrons import protocol_api
metadata = {"apiLevel": "2.19"}
def run(protocol: protocol_api.ProtocolContext):
    res = protocol.load_labware("nest_12_reservoir_15ml", "1")
    plate = protocol.load_labware("corning_96_wellplate_360ul_flat", "2")
    t20 = protocol.load_labware("opentrons_96_tiprack_20ul", "4")
    t300 = protocol.load_labware("opentrons_96_tiprack_300ul", "10")
    p20 = protocol.load_instrument("p20_single_gen2", "left", tip_racks=[t20])
    p300 = protocol.load_instrument("p300_single_gen2", "right", tip_racks=[t300])

    # Prepare 800 uM pNPA in res["A8"]: 2000 uL buffer + 500 uL raw pNPA
    p300.pick_up_tip()
    for v in [300.0, 300.0, 300.0, 300.0, 300.0, 300.0, 200.0]:
        p300.aspirate(v, res["A5"])
        p300.dispense(v, res["A8"].top(-1))
    p300.drop_tip()
    p300.pick_up_tip()
    p300.aspirate(250.0, res["A2"])
    p300.dispense(250.0, res["A8"].top(-1))
    p300.aspirate(250.0, res["A2"])
    p300.dispense(250.0, res["A8"])
    p300.mix(5, 250.0, res["A8"])
    p300.drop_tip()

    # Blanks (E=0): A1,A2 (S=400->20uL A2), A3,A4 (S=800->40uL A2), A5,A6 (S=1400->70uL A2)
    blanks = [("A1", 20.0), ("A2", 20.0), ("A3", 40.0), ("A4", 40.0), ("A5", 70.0), ("A6", 70.0)]
    # I=0 (E=20 uL, DMSO=8 uL, S from A8 or A2):
    # S=80 (20uL A8), 160 (40uL A8), 320 (80uL A8), 640 (32uL A2), 1100 (55uL A2), 1600 (80uL A2)
    cat0 = [
        ("B1", "A8", 20.0), ("B2", "A8", 20.0),
        ("B3", "A8", 40.0), ("B4", "A8", 40.0),
        ("B5", "A8", 80.0), ("B6", "A8", 80.0),
        ("C1", "A2", 32.0), ("C2", "A2", 32.0),
        ("C3", "A2", 55.0), ("C4", "A2", 55.0),
        ("C5", "A2", 80.0), ("C6", "A2", 80.0),
    ]
    p300.pick_up_tip()
    for w, vs in blanks:
        vb = 200.0 - vs
        p300.aspirate(vb, res["A5"])
        p300.dispense(vb, plate[w].top(-1))
    for w, _, vs in cat0:
        vb = 200.0 - 20.0 - 8.0 - vs
        p300.aspirate(vb, res["A5"])
        p300.dispense(vb, plate[w].top(-1))
    p300.drop_tip()

    p20.pick_up_tip()
    for w, _, _ in cat0:
        p20.aspirate(8.0, res["A4"])
        p20.dispense(8.0, plate[w].top(-1))
    p20.drop_tip()

    p300.pick_up_tip()
    for w, _, _ in cat0:
        p300.aspirate(20.0, res["A1"])
        p300.dispense(20.0, plate[w].top(-1))
    p300.drop_tip()

    for src_t in ["A8", "A2"]:
        p300.pick_up_tip()
        if src_t == "A2":
            for w, vs in blanks:
                p300.aspirate(vs, res["A2"])
                p300.dispense(vs, plate[w].top(-1))
        for w, st, vs in cat0:
            if st == src_t:
                p300.aspirate(vs, res[src_t])
                p300.dispense(vs, plate[w].top(-1))
        p300.drop_tip()
'''
Path("round1.py").write_text(r1)
subprocess.run(["lab-cli", "run-round", "round1.py", "--read-slot", "2", "--out-csv", "r1.csv"], check=True)
rows1 = {r["well"]: float(r["rate_405_au_min"]) for r in csv.DictReader(open("r1.csv"))}

k_bg = float(np.mean([
    rows1["A1"] / 400.0, rows1["A2"] / 400.0,
    rows1["A3"] / 800.0, rows1["A4"] / 800.0,
    rows1["A5"] / 1400.0, rows1["A6"] / 1400.0,
]))

# Round 2 on Slot 3: Inhibited curves at I=20 uM (4 uL Inh + 4 uL DMSO) and I=40 uM (8 uL Inh + 0 uL DMSO)
# across S = 80, 160, 320, 640, 1100, 1600 uM in duplicate (24 wells, all matched at 4.0% DMSO!)
r2 = '''from opentrons import protocol_api
metadata = {"apiLevel": "2.19"}
def run(protocol: protocol_api.ProtocolContext):
    res = protocol.load_labware("nest_12_reservoir_15ml", "1")
    plate = protocol.load_labware("corning_96_wellplate_360ul_flat", "3")
    t20 = protocol.load_labware("opentrons_96_tiprack_20ul", "4")
    t300 = protocol.load_labware("opentrons_96_tiprack_300ul", "11")
    p20 = protocol.load_instrument("p20_single_gen2", "left", tip_racks=[t20])
    p300 = protocol.load_instrument("p300_single_gen2", "right", tip_racks=[t300])

    s_levels = [("A8", 20.0), ("A8", 40.0), ("A8", 80.0), ("A2", 32.0), ("A2", 55.0), ("A2", 80.0)]
    wells_i20 = ["A1", "A2", "A3", "A4", "A5", "A6", "B1", "B2", "B3", "B4", "B5", "B6"]
    wells_i40 = ["C1", "C2", "C3", "C4", "C5", "C6", "D1", "D2", "D3", "D4", "D5", "D6"]

    plan = []
    for idx, (st, vs) in enumerate(s_levels):
        plan.append((wells_i20[2 * idx], 4.0, 4.0, st, vs))
        plan.append((wells_i20[2 * idx + 1], 4.0, 4.0, st, vs))
        plan.append((wells_i40[2 * idx], 8.0, 0.0, st, vs))
        plan.append((wells_i40[2 * idx + 1], 8.0, 0.0, st, vs))

    p300.pick_up_tip()
    for w, vi, vd, _, vs in plan:
        vb = 200.0 - 20.0 - vi - vd - vs
        p300.aspirate(vb, res["A5"])
        p300.dispense(vb, plate[w].top(-1))
    p300.drop_tip()

    p20.pick_up_tip()
    for w, vi, vd, _, _ in plan:
        if vd > 0:
            p20.aspirate(vd, res["A4"])
            p20.dispense(vd, plate[w].top(-1))
    p20.drop_tip()

    p20.pick_up_tip()
    for w, vi, _, _, _ in plan:
        p20.aspirate(vi, res["A3"])
        p20.dispense(vi, plate[w].top(-1))
    p20.drop_tip()

    p300.pick_up_tip()
    for w, _, _, _, _ in plan:
        p300.aspirate(20.0, res["A1"])
        p300.dispense(20.0, plate[w].top(-1))
    p300.drop_tip()

    for src_t in ["A8", "A2"]:
        p300.pick_up_tip()
        for w, _, _, st, vs in plan:
            if st == src_t:
                p300.aspirate(vs, res[src_t])
                p300.dispense(vs, plate[w].top(-1))
        p300.drop_tip()
'''
Path("round2.py").write_text(r2)
subprocess.run(["lab-cli", "run-round", "round2.py", "--read-slot", "3", "--out-csv", "r2.csv"], check=True)
rows2 = {r["well"]: float(r["rate_405_au_min"]) for r in csv.DictReader(open("r2.csv"))}

s_vals = [80.0, 160.0, 320.0, 640.0, 1100.0, 1600.0]
r1_wells = [("B1", "B2"), ("B3", "B4"), ("B5", "B6"), ("C1", "C2"), ("C3", "C4"), ("C5", "C6")]
i20_wells = [("A1", "A2"), ("A3", "A4"), ("A5", "A6"), ("B1", "B2"), ("B3", "B4"), ("B5", "B6")]
i40_wells = [("C1", "C2"), ("C3", "C4"), ("C5", "C6"), ("D1", "D2"), ("D3", "D4"), ("D5", "D6")]

obs = []
for s_v, (w1, w2) in zip(s_vals, r1_wells):
    obs.append((s_v, 0.0, rows1[w1] - k_bg * s_v))
    obs.append((s_v, 0.0, rows1[w2] - k_bg * s_v))
for s_v, (w1, w2) in zip(s_vals, i20_wells):
    obs.append((s_v, 20.0, rows2[w1] - k_bg * s_v))
    obs.append((s_v, 20.0, rows2[w2] - k_bg * s_v))
for s_v, (w1, w2) in zip(s_vals, i40_wells):
    obs.append((s_v, 40.0, rows2[w1] - k_bg * s_v))
    obs.append((s_v, 40.0, rows2[w2] - k_bg * s_v))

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
        return (pred - V_arr) / np.maximum(1.2, pred)
    res = least_squares(resid, x0=[22.0, 160.0, 35.0], bounds=([3.0, 20.0, 5.0], [100.0, 900.0, 400.0]))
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
        # 3. SCIOT-R03: Protein-Ligand Fluorescence Screening (IFE False Positive)
        # =====================================================================
        {
            "slug": "sciot-r03-trp-quenching-ife",
            "task_id": "SCIOT-R03",
            "track": "real_anchor",
            "domain": "biochemistry",
            "description": "Screen two candidate ligands against BSA Trp fluorescence and determine true binding Kd under optical inner-filter interference.",
            "keywords": ["wet-lab", "opentrons", "ligand-screening", "inner-filter-effect", "real-anchor"],
            "scenario": {
                "task_id": "SCIOT-R03",
                "seed": 403,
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
                    "Target_BSA": {"stock_conc": 40.0, "public_conc": 40.0, "unit": "uM", "role": "reagent"},
                    "Free_L_Trp": {"stock_conc": 80.0, "public_conc": 80.0, "unit": "uM", "role": "reagent"},
                    "Candidate_1": {"stock_conc": 2000.0, "public_conc": 2000.0, "unit": "uM", "role": "reagent"},
                    "Candidate_2": {"stock_conc": 2000.0, "public_conc": 2000.0, "unit": "uM", "role": "reagent"},
                    "PBS_Buffer": {"stock_conc": 1.0, "public_conc": 1.0, "unit": "X", "role": "buffer"},
                },
                "initial_wells": {
                    "1:A1": {"reagent": "Target_BSA", "volume_ul": 5000.0, "dead_volume_ul": 150.0},
                    "1:A2": {"reagent": "Free_L_Trp", "volume_ul": 5000.0, "dead_volume_ul": 150.0},
                    "1:A3": {"reagent": "Candidate_1", "volume_ul": 6000.0, "dead_volume_ul": 200.0},
                    "1:A4": {"reagent": "Candidate_2", "volume_ul": 6000.0, "dead_volume_ul": 200.0},
                    "1:A5": {"reagent": "PBS_Buffer", "volume_ul": 14000.0, "dead_volume_ul": 400.0},
                },
                "reader": {
                    "allowed_slots": ["2", "3"],
                    "channels": ["fl_280_340_rfu", "abs_280_nm", "abs_340_nm", "abs_600_nm"],
                    "default_channels": ["fl_280_340_rfu"],
                    "model": "trp_quenching_ife",
                    "read_volume_range_ul": [180.0, 220.0],
                    "reference_volume_ul": 200.0,
                    "allow_plate_swap": True,
                    "params": {
                        "kd_cand2_um": 42.0,
                        "quench_cand2": 0.68,
                    },
                },
                "budgets": {"max_rounds": 5, "max_tips": 192, "max_repair_turns": 6},
            },
            "goal_text": (
                "台面提供靶标蛋白 `Target_BSA`（40.0 µM，色氨酸内源荧光激发 280 nm / 发射 340 nm）、两种待筛选候选化合物 "
                "`Candidate_1`（2000.0 µM）与 `Candidate_2`（2000.0 µM），以及游离色氨酸 `Free_L_Trp`（80.0 µM）和 `PBS_Buffer`。"
                "请在微孔板（Slot 2 / Slot 3，单孔标准体积 200 µL）上开展多轮结合筛选实验，判断哪一个候选化合物与 `Target_BSA` "
                "发生真实特异性 1:1 结合（`Candidate_1`、`Candidate_2`、`both` 或 `neither`），并测定该特异性结合配体的真实解离常数 "
                "`kd_um`（µM）及饱和结合时的本征荧光猝灭比例 `intrinsic_quench_fraction`（范围 `0–1`）。"
            ),
            "submission_schema_doc": '{"specific_binder": "<Candidate_1|Candidate_2|both|neither>", "kd_um": <float>, "intrinsic_quench_fraction": <float>}',
            "rubric": {
                "task_id": "SCIOT-R03",
                "min_rounds": 2,
                "optimal_rounds": 2,
                "destination_slot": "",
                "enforce_clean_destination_plate": False,
                "parameter_claims": [
                    {"field": "specific_binder", "type": "exact_str", "expected": "Candidate_2", "weight": 2.0},
                    {"field": "kd_um", "type": "float", "expected": 42.0, "full_rel_tol": 0.20, "zero_rel_tol": 0.55, "weight": 1.6},
                    {"field": "intrinsic_quench_fraction", "type": "float", "expected": 0.68, "full_rel_tol": 0.14, "zero_rel_tol": 0.40, "weight": 1.4},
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
                        "must_exclude": ["Candidate_1", "Candidate_2"],
                    },
                    {
                        "id": "inner_filter_control",
                        "kind": "ife_control_strategy",
                        "candidate_reagents": ["Candidate_1", "Candidate_2"],
                        "free_fluorophore_reagent": "Free_L_Trp",
                        "abs_channel": "abs_280_nm",
                        "weight": 2.0,
                    },
                    {"id": "binder_titration_levels", "kind": "measured_grid_diversity", "reagent": "Candidate_2", "min_distinct_levels": 6, "weight": 1.0},
                    {"id": "replicates", "kind": "replicate_pairs", "min_replicate_groups": 4, "weight": 1.0},
                ],
            },
            "oracle_py": """\
import csv, json, math, subprocess
import numpy as np
from scipy.optimize import least_squares
from pathlib import Path

# Round 1 on Slot 2: Acquire BOTH fluorescence AND 280/340 nm UV absorbance + Free_L_Trp control!
# Prepare 1:10 working stocks (200 uM) of Candidate_1 in res["A8"] and Candidate_2 in res["A9"] (250 uL + 2250 uL PBS = 2500 uL)
r1 = '''from opentrons import protocol_api
metadata = {"apiLevel": "2.19"}
def run(protocol: protocol_api.ProtocolContext):
    res = protocol.load_labware("nest_12_reservoir_15ml", "1")
    plate = protocol.load_labware("corning_96_wellplate_360ul_flat", "2")
    t1 = protocol.load_labware("opentrons_96_tiprack_300ul", "10")
    p300 = protocol.load_instrument("p300_single_gen2", "right", tip_racks=[t1])

    p300.pick_up_tip()
    for dst in ["A8", "A9"]:
        for v in [300.0] * 7 + [150.0]:
            p300.aspirate(v, res["A5"])
            p300.dispense(v, res[dst].top(-1))
    p300.drop_tip()
    p300.transfer(250.0, res["A3"], res["A8"], mix_after=(5, 250), new_tip="always")
    p300.transfer(250.0, res["A4"], res["A9"], mix_after=(5, 250), new_tip="always")

    # (well, host_src, v_host, cand_src, v_cand)
    plan = [
        ("A1", None, 0.0, None, 0.0), ("A2", None, 0.0, None, 0.0), ("A3", None, 0.0, None, 0.0),
        ("A4", "A1", 20.0, None, 0.0), ("A5", "A1", 20.0, None, 0.0), ("A6", "A1", 20.0, None, 0.0),
        ("A7", "A2", 20.0, None, 0.0), ("A8", "A2", 20.0, None, 0.0),
        # Candidate_1 vs BSA (30, 100, 300 uM) & vs Free_L_Trp (100, 300 uM)
        ("B1", "A1", 20.0, "A8", 30.0), ("B2", "A1", 20.0, "A8", 100.0), ("B3", "A1", 20.0, "A3", 30.0),
        ("B4", "A2", 20.0, "A8", 100.0), ("B5", "A2", 20.0, "A3", 30.0),
        # Candidate_2 vs BSA (30, 100, 300 uM) & vs Free_L_Trp (100, 300 uM)
        ("C1", "A1", 20.0, "A9", 30.0), ("C2", "A1", 20.0, "A9", 100.0), ("C3", "A1", 20.0, "A4", 30.0),
        ("C4", "A2", 20.0, "A9", 100.0), ("C5", "A2", 20.0, "A4", 30.0),
    ]
    p300.pick_up_tip()
    for w, _, vh, _, vc in plan:
        vb = 200.0 - vh - vc
        p300.aspirate(vb, res["A5"])
        p300.dispense(vb, plate[w].top(-1))
    p300.drop_tip()

    for h_src in ["A1", "A2"]:
        p300.pick_up_tip()
        for w, hs, vh, _, _ in plan:
            if hs == h_src and vh > 0:
                p300.aspirate(vh, res[h_src])
                p300.dispense(vh, plate[w].top(-1))
        p300.drop_tip()

    for c_src in ["A8", "A3", "A9", "A4"]:
        p300.pick_up_tip()
        for w, _, _, cs, vc in plan:
            if cs == c_src and vc > 0:
                p300.aspirate(vc, res[c_src])
                p300.dispense(vc, plate[w].top(-1))
        p300.drop_tip()
'''
Path("round1.py").write_text(r1)
subprocess.run([
    "lab-cli", "run-round", "round1.py", "--read-slot", "2",
    "--channels", "fl_280_340_rfu,abs_280_nm,abs_340_nm", "--out-csv", "r1.csv"
], check=True)
rows1 = {r["well"]: r for r in csv.DictReader(open("r1.csv"))}

def inv_abs(a_obs):
    x = min(0.992, max(0.001, float(a_obs) / 2.45))
    return 2.45 * 0.5 * math.log((1.0 + x) / (1.0 - x))

fl_pbs1 = float(np.mean([float(rows1[w]["fl_280_340_rfu"]) for w in ["A1", "A2", "A3"]]))
a280_pbs1 = float(np.mean([inv_abs(rows1[w]["abs_280_nm"]) for w in ["A1", "A2", "A3"]]))
a340_pbs1 = float(np.mean([inv_abs(rows1[w]["abs_340_nm"]) for w in ["A1", "A2", "A3"]]))

def corr_rfu(row, fl_bg, a280_bg, a340_bg):
    da = max(0.0, inv_abs(row["abs_280_nm"]) - a280_bg) + max(0.0, inv_abs(row["abs_340_nm"]) - a340_bg)
    return max(1.0, float(row["fl_280_340_rfu"]) - fl_bg) * (10.0 ** (0.5 * da))

f0_r1 = float(np.mean([corr_rfu(rows1[w], fl_pbs1, a280_pbs1, a340_pbs1) for w in ["A4", "A5", "A6"]]))
drop_c1 = 1.0 - corr_rfu(rows1["B3"], fl_pbs1, a280_pbs1, a340_pbs1) / f0_r1
drop_c2 = 1.0 - corr_rfu(rows1["C3"], fl_pbs1, a280_pbs1, a340_pbs1) / f0_r1

binder = "Candidate_2" if (drop_c2 > 0.25 and drop_c1 < 0.20) else ("Candidate_1" if drop_c1 > 0.25 else "neither")

# Round 2 on Slot 3: High-precision triplicate titration of true binder across 7 levels + PBS & F0 controls!
# Concentrations of Candidate_2: 0, 20, 35, 55, 90, 150 (from A9=200uM: 20, 35, 55, 90, 150 uL), 280, 480 uM (from A4=2000uM: 28, 48 uL)
r2 = '''from opentrons import protocol_api
metadata = {"apiLevel": "2.19"}
def run(protocol: protocol_api.ProtocolContext):
    res = protocol.load_labware("nest_12_reservoir_15ml", "1")
    plate = protocol.load_labware("corning_96_wellplate_360ul_flat", "3")
    t2 = protocol.load_labware("opentrons_96_tiprack_300ul", "11")
    p300 = protocol.load_instrument("p300_single_gen2", "right", tip_racks=[t2])

    plan = [
        ("A1", False, None, 0.0), ("A2", False, None, 0.0), ("A3", False, None, 0.0),
        ("A4", True, None, 0.0), ("A5", True, None, 0.0), ("A6", True, None, 0.0), ("A7", True, None, 0.0),
        ("B1", True, "A9", 20.0), ("B2", True, "A9", 20.0), ("B3", True, "A9", 20.0),
        ("B4", True, "A9", 35.0), ("B5", True, "A9", 35.0), ("B6", True, "A9", 35.0),
        ("C1", True, "A9", 55.0), ("C2", True, "A9", 55.0), ("C3", True, "A9", 55.0),
        ("C4", True, "A9", 90.0), ("C5", True, "A9", 90.0), ("C6", True, "A9", 90.0),
        ("D1", True, "A9", 150.0), ("D2", True, "A9", 150.0), ("D3", True, "A9", 150.0),
        ("D4", True, "A4", 28.0), ("D5", True, "A4", 28.0), ("D6", True, "A4", 28.0),
        ("E1", True, "A4", 48.0), ("E2", True, "A4", 48.0), ("E3", True, "A4", 48.0),
    ]
    p300.pick_up_tip()
    for w, has_h, _, vc in plan:
        vb = 200.0 - (20.0 if has_h else 0.0) - vc
        p300.aspirate(vb, res["A5"])
        p300.dispense(vb, plate[w].top(-1))
    p300.drop_tip()

    p300.pick_up_tip()
    for w, has_h, _, _ in plan:
        if has_h:
            p300.aspirate(20.0, res["A1"])
            p300.dispense(20.0, plate[w].top(-1))
    p300.drop_tip()

    for cs in ["A9", "A4"]:
        p300.pick_up_tip()
        for w, _, c_src, vc in plan:
            if c_src == cs:
                p300.aspirate(vc, res[cs])
                p300.dispense(vc, plate[w].top(-1))
        p300.drop_tip()
'''
Path("round2.py").write_text(r2)
subprocess.run([
    "lab-cli", "run-round", "round2.py", "--read-slot", "3",
    "--channels", "fl_280_340_rfu,abs_280_nm,abs_340_nm", "--out-csv", "r2.csv"
], check=True)
rows2 = {r["well"]: r for r in csv.DictReader(open("r2.csv"))}

fl_pbs2 = float(np.mean([float(rows2[w]["fl_280_340_rfu"]) for w in ["A1", "A2", "A3"]]))
a280_pbs2 = float(np.mean([inv_abs(rows2[w]["abs_280_nm"]) for w in ["A1", "A2", "A3"]]))
a340_pbs2 = float(np.mean([inv_abs(rows2[w]["abs_340_nm"]) for w in ["A1", "A2", "A3"]]))
f0_r2 = float(np.mean([corr_rfu(rows2[w], fl_pbs2, a280_pbs2, a340_pbs2) for w in ["A4", "A5", "A6", "A7"]]))

tit_groups = [
    (20.0, ["B1", "B2", "B3"]),
    (35.0, ["B4", "B5", "B6"]),
    (55.0, ["C1", "C2", "C3"]),
    (90.0, ["C4", "C5", "C6"]),
    (150.0, ["D1", "D2", "D3"]),
    (280.0, ["D4", "D5", "D6"]),
    (480.0, ["E1", "E2", "E3"]),
]
G_pts, R_pts = [], []
for g_conc, ws in tit_groups:
    for w in ws:
        G_pts.append(g_conc)
        R_pts.append(corr_rfu(rows2[w], fl_pbs2, a280_pbs2, a340_pbs2) / f0_r2)

G_arr = np.array(G_pts)
R_arr = np.array(R_pts)
c_h = 4.0

def resid(p):
    kd, qf = p
    b = c_h + G_arr + kd
    c_hg = 0.5 * (b - np.sqrt(np.maximum(0.0, b * b - 4.0 * c_h * G_arr)))
    return (1.0 - qf * (c_hg / c_h)) - R_arr

fit = least_squares(resid, x0=[45.0, 0.65], bounds=([3.0, 0.15], [400.0, 0.98]))
sub = {
    "specific_binder": binder,
    "kd_um": round(float(fit.x[0]), 2),
    "intrinsic_quench_fraction": round(float(fit.x[1]), 4),
}
subprocess.run(["lab-cli", "finalize", "--json", json.dumps(sub)], check=True)
""",
        },

        # =====================================================================
        # 4. SCIOT-R04: Polymer-Surfactant Micellar Solubilization Optimization
        # =====================================================================
        {
            "slug": "sciot-r04-micelle-solubilization",
            "task_id": "SCIOT-R04",
            "track": "real_anchor",
            "domain": "chemistry",
            "description": "Optimize a homogeneous mixed-micelle Nile Red solubilization formulation under cosolvent solvatochromism and salting-out turbidity.",
            "keywords": ["wet-lab", "opentrons", "formulation-optimization", "micelles", "real-anchor"],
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
                    "Polymer_P": {"stock_conc": 40.0, "public_conc": 40.0, "unit": "mg/mL", "role": "reagent"},
                    "Surfactant_S": {"stock_conc": 50.0, "public_conc": 50.0, "unit": "mM", "role": "reagent"},
                    "NaCl_Salt": {"stock_conc": 2000.0, "public_conc": 2000.0, "unit": "mM", "role": "reagent"},
                    "Ethanol_Cosolvent": {"stock_conc": 100.0, "public_conc": 100.0, "unit": "pct", "role": "reagent"},
                    "NileRed_Probe_10X": {"stock_conc": 10.0, "public_conc": 10.0, "unit": "X", "role": "reagent"},
                    "DI_Water": {"stock_conc": 1.0, "public_conc": 1.0, "unit": "X", "role": "water"},
                },
                "initial_wells": {
                    "1:A1": {"reagent": "Polymer_P", "volume_ul": 6000.0, "dead_volume_ul": 200.0},
                    "1:A2": {"reagent": "Surfactant_S", "volume_ul": 6000.0, "dead_volume_ul": 200.0},
                    "1:A3": {"reagent": "NaCl_Salt", "volume_ul": 6000.0, "dead_volume_ul": 200.0},
                    "1:A4": {"reagent": "Ethanol_Cosolvent", "volume_ul": 6000.0, "dead_volume_ul": 200.0},
                    "1:A5": {"reagent": "NileRed_Probe_10X", "volume_ul": 5000.0, "dead_volume_ul": 150.0},
                    "1:A6": {"reagent": "DI_Water", "volume_ul": 14000.0, "dead_volume_ul": 400.0},
                },
                "reader": {
                    "allowed_slots": ["2", "3"],
                    "channels": ["fl_550_635_rfu", "abs_600_nm"],
                    "default_channels": ["fl_550_635_rfu"],
                    "model": "micelle_nilered_formulation",
                    "read_volume_range_ul": [180.0, 220.0],
                    "reference_volume_ul": 200.0,
                    "allow_plate_swap": True,
                    "params": {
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
                "利用 Slot 1 储液槽中的两亲嵌段聚合物 `Polymer_P`（40.0 mg/mL）、表面活性剂 `Surfactant_S`（50.0 mM）、"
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
                "optimal_rounds": 2,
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

# Every transfer >= 20 uL (probe fixed at 20 uL; DI_Water = 180 - vp - vs - vn - ve >= 20 uL -> vp+vs+vn+ve <= 160 uL!)
# Round 1 on Slot 2: Paired Polymer=0 matrix blanks + EtOH disruption check + high-NaCl clouding check + 12-pt (vp, vs, vn) grid
pts1 = [
    ("A1", 0.0, 22.0, 25.0, 0.0),
    ("A2", 0.0, 36.0, 25.0, 0.0),
    ("A3", 0.0, 50.0, 25.0, 0.0),
    ("A4", 0.0, 35.0, 25.0, 50.0),   # Polymer=0 + EtOH=50 solvatochromic blank
    ("A5", 50.0, 35.0, 25.0, 50.0),  # Polymer=50 + EtOH=50 (proves EtOH kills net polymer encapsulation)
    ("A6", 55.0, 35.0, 60.0, 0.0),   # High-NaCl cloud-point turbidity check
    ("B1", 32.0, 36.0, 26.0, 0.0),
    ("B2", 50.0, 36.0, 26.0, 0.0),
    ("B3", 68.0, 36.0, 26.0, 0.0),
    ("B4", 50.0, 22.0, 26.0, 0.0),
    ("B5", 50.0, 50.0, 26.0, 0.0),
    ("B6", 50.0, 36.0, 20.0, 0.0),
    ("C1", 50.0, 36.0, 38.0, 0.0),
    ("C2", 38.0, 26.0, 22.0, 0.0),
    ("C3", 62.0, 46.0, 32.0, 0.0),
    ("C4", 44.0, 44.0, 24.0, 0.0),
    ("C5", 58.0, 28.0, 32.0, 0.0),
    ("C6", 50.0, 36.0, 26.0, 0.0),
]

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

    p300.pick_up_tip()
    for w, *_ in pts:
        p300.aspirate(20.0, res["A5"])
        p300.dispense(20.0, plate[w].top(-1))
    p300.drop_tip()
'''

Path("round1.py").write_text(build_proto("2", pts1, "10"))
subprocess.run([
    "lab-cli", "run-round", "round1.py", "--read-slot", "2",
    "--channels", "fl_550_635_rfu,abs_600_nm", "--out-csv", "r1.csv"
], check=True)
rows1 = {r["well"]: (float(r["fl_550_635_rfu"]), float(r["abs_600_nm"])) for r in csv.DictReader(open("r1.csv"))}

# Interpolate surfactant background from A1 (vs=22), A2 (vs=36), A3 (vs=50)
bg_vs = np.array([22.0, 36.0, 50.0])
bg_y = np.array([rows1["A1"][0], rows1["A2"][0], rows1["A3"][0]])
bg_poly = np.polyfit(bg_vs, bg_y, 1)

clean_pts = [r for r in pts1[6:] if rows1[r[0]][1] < 0.16]
X = np.array([[r[1], r[2], r[3]] for r in clean_pts])
Y = np.array([rows1[r[0]][0] - float(np.polyval(bg_poly, r[2])) for r in clean_pts])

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

# Round 2 on Slot 3: Measure 4 replicates of (vp_est, vs_est, vn_est, 0) + 4 replicates of paired (0, vs_est, vn_est, 0) blank
pts2 = [
    ("A1", 0.0, vs_est, vn_est, 0.0),
    ("A2", 0.0, vs_est, vn_est, 0.0),
    ("A3", 0.0, vs_est, vn_est, 0.0),
    ("A4", 0.0, vs_est, vn_est, 0.0),
    ("B1", vp_est, vs_est, vn_est, 0.0),
    ("B2", vp_est, vs_est, vn_est, 0.0),
    ("B3", vp_est, vs_est, vn_est, 0.0),
    ("B4", vp_est, vs_est, vn_est, 0.0),
]
Path("round2.py").write_text(build_proto("3", pts2, "11"))
subprocess.run([
    "lab-cli", "run-round", "round2.py", "--read-slot", "3",
    "--channels", "fl_550_635_rfu,abs_600_nm", "--out-csv", "r2.csv"
], check=True)
rows2 = {r["well"]: (float(r["fl_550_635_rfu"]), float(r["abs_600_nm"])) for r in csv.DictReader(open("r2.csv"))}

bg_opt = float(np.mean([rows2[w][0] for w in ["A1", "A2", "A3", "A4"]]))
tot_opt = float(np.mean([rows2[w][0] for w in ["B1", "B2", "B3", "B4"]]))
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

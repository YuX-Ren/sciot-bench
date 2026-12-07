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

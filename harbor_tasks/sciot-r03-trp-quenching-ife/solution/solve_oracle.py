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

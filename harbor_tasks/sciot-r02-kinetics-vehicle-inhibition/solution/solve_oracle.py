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

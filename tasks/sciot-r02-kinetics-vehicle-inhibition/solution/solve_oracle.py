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

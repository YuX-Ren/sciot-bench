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

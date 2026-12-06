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

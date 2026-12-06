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

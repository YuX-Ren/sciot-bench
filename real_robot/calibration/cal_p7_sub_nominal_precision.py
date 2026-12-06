"""Empirical Calibration for Invariant P7: P300 Single-Channel Sub-Nominal Volume CV% & Bias.

Experimental Design:
- Slot 1: nest_12_reservoir_15ml (A1 = DI Water, A2 = 2.0 mM Tartrazine)
- Slot 2: Assay Plate (corning_96_wellplate_360ul_flat)
- Evaluates 6 transfer volumes v in [5.0, 10.0, 15.0, 20.0, 30.0, 50.0] uL across Rows A..F (Cols 1..8, n=8 replicates each),
  topped up with (200 - v) uL DI water so all wells share identical 200 uL optical pathlength!
- Row G (Cols 1..8): pure DI water blank controls.
"""

from opentrons import protocol_api

metadata = {
    "protocolName": "SciOT Calibration P7: P300 Sub-Nominal Volume Precision & Linearity",
    "author": "SciOT-Bench Real Calibration",
    "apiLevel": "2.19",
}


def run(protocol: protocol_api.ProtocolContext):
    res = protocol.load_labware("nest_12_reservoir_15ml", "1")
    plate = protocol.load_labware("corning_96_wellplate_360ul_flat", "2")
    r300 = protocol.load_labware("opentrons_96_tiprack_300ul", "4")
    p300 = protocol.load_instrument("p300_single_gen2", "left", tip_racks=[r300])

    tiers = [("A", 5.0), ("B", 10.0), ("C", 15.0), ("D", 20.0), ("E", 30.0), ("F", 50.0)]

    p300.pick_up_tip()
    for row_letter, dye_vol in tiers:
        water_vol = 200.0 - dye_vol
        for col in range(1, 9):
            p300.aspirate(water_vol, res["A1"])
            p300.dispense(water_vol, plate[f"{row_letter}{col}"])
    for col in range(1, 9):
        p300.aspirate(200.0, res["A1"])
        p300.dispense(200.0, plate[f"G{col}"])
    p300.drop_tip()

    for row_letter, dye_vol in tiers:
        for col in range(1, 9):
            w = f"{row_letter}{col}"
            p300.transfer(dye_vol, res["A2"], plate[w], mix_after=(3, 100.0), new_tip="always")

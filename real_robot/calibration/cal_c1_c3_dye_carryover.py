"""Empirical Calibration for Invariants C1 & C3: Non-Contact Dispense Height vs Fill Fraction Carryover.

Experimental Design (96-well plate reader @ 425 nm):
- Slot 1: nest_12_reservoir_15ml (A1 = DI Water, A2 = 2.0 mM Tartrazine dye)
- Slot 2: Donor/Contact Challenge Plate (corning_96_wellplate_360ul_flat)
- Slot 3: Clean Witness Plate (corning_96_wellplate_360ul_flat, read at 425 nm after run!)
- Tests 6 top-dispense offsets z in [-1.0, -2.0, -3.0, -4.0, -5.0, -6.0] mm (Cols 1..6)
  across 4 pre-fill volumes [90, 180, 250, 300] uL (Rows A-B, C-D, E-F, G-H; duplicate per condition = 48 challenges).
- Col 12 on Witness Plate = 8 negative water blanks (A12-D12) + 4 positive 1:100 dye standards (E12-H12).
"""

from opentrons import protocol_api

metadata = {
    "protocolName": "SciOT Calibration C1/C3: Top-Offset Meniscus & Splash Carryover",
    "author": "SciOT-Bench Real Calibration",
    "apiLevel": "2.19",
}


def run(protocol: protocol_api.ProtocolContext):
    res = protocol.load_labware("nest_12_reservoir_15ml", "1")
    challenge = protocol.load_labware("corning_96_wellplate_360ul_flat", "2")
    witness = protocol.load_labware("corning_96_wellplate_360ul_flat", "3")
    r1 = protocol.load_labware("opentrons_96_tiprack_300ul", "4")
    p300 = protocol.load_instrument("p300_single_gen2", "left", tip_racks=[r1])

    z_offsets = [-1.0, -2.0, -3.0, -4.0, -5.0, -6.0]
    fill_tiers = [("AB", 90.0), ("CD", 180.0), ("EF", 250.0), ("GH", 300.0)]

    # Step 1: Prefill witness plate blanks (A12-D12) and pre-seed challenge plate with concentrated Tartrazine
    p300.pick_up_tip()
    for r in "ABCD":
        p300.aspirate(200.0, res["A1"])
        p300.dispense(200.0, witness[f"{r}12"])
    p300.drop_tip()

    p300.pick_up_tip()
    for rows, fill_vol in fill_tiers:
        for r in rows:
            for col_idx in range(1, 7):
                p300.aspirate(fill_vol, res["A2"])
                p300.dispense(fill_vol, challenge[f"{r}{col_idx}"])
    p300.drop_tip()

    # Step 2: For each (fill_vol, z_offset), aspirate 220 uL pure water, dispense 20 uL at top(z) over dyed challenge well,
    # then dispense remaining 200 uL into clean witness well and mix to elute any tip-exterior dye carryover!
    for rows, _ in fill_tiers:
        for r in rows:
            for idx, z_mm in enumerate(z_offsets, start=1):
                w = f"{r}{idx}"
                p300.pick_up_tip()
                p300.aspirate(220.0, res["A1"])
                p300.dispense(20.0, challenge[w].top(z_mm))
                p300.dispense(200.0, witness[w].bottom(1.0))
                p300.mix(3, 120.0, witness[w].bottom(1.0))
                p300.drop_tip()

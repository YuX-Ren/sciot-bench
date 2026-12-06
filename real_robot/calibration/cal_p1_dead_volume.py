"""Empirical Calibration for Invariant P1: Usable Dead Volume in 12-Well Reservoir & 1.5 mL Tuberack.

Experimental Design:
- Slot 1: nest_12_reservoir_15ml (A1 pre-filled with EXACTLY 1000 uL 0.5 mM Tartrazine; A2 = DI Water)
- Slot 2: opentrons_24_tuberack_eppendorf_1.5ml_safelock_snapcap (A1 pre-filled with EXACTLY 200 uL 0.5 mM Tartrazine)
- Slot 3: Witness Plate (corning_96_wellplate_360ul_flat, pre-filled with 150 uL DI water per well)
- Depletes Reservoir A1 in eighteen 50 uL steps (1000 -> 100 uL) into Witness A1..B6,
  and Tuberack A1 in eight 20 uL steps (200 -> 40 uL) into Witness C1..C8.
- Absorbance drop >5% at 425 nm identifies empirical air-aspiration onset (true dead volume).
"""

from opentrons import protocol_api

metadata = {
    "protocolName": "SciOT Calibration P1: Empirical Dead-Volume Depletion Curve",
    "author": "SciOT-Bench Real Calibration",
    "apiLevel": "2.19",
}


def run(protocol: protocol_api.ProtocolContext):
    res = protocol.load_labware("nest_12_reservoir_15ml", "1")
    tubes = protocol.load_labware("opentrons_24_tuberack_eppendorf_1.5ml_safelock_snapcap", "2")
    witness = protocol.load_labware("corning_96_wellplate_360ul_flat", "3")
    r300 = protocol.load_labware("opentrons_96_tiprack_300ul", "4")
    p300 = protocol.load_instrument("p300_single_gen2", "left", tip_racks=[r300])

    res_targets = [f"A{i}" for i in range(1, 13)] + [f"B{i}" for i in range(1, 7)]
    tube_targets = [f"C{i}" for i in range(1, 9)]
    blanks = ["D1", "D2", "D3", "D4"]

    p300.pick_up_tip()
    for w in res_targets:
        p300.aspirate(150.0, res["A2"])
        p300.dispense(150.0, witness[w])
    for w in tube_targets:
        p300.aspirate(180.0, res["A2"])
        p300.dispense(180.0, witness[w])
    for w in blanks:
        p300.aspirate(200.0, res["A2"])
        p300.dispense(200.0, witness[w])
    p300.drop_tip()

    for w in res_targets:
        p300.transfer(50.0, res["A1"].bottom(1.0), witness[w], mix_after=(3, 100.0), new_tip="always")

    for w in tube_targets:
        p300.transfer(20.0, tubes["A1"].bottom(1.0), witness[w], mix_after=(3, 100.0), new_tip="always")

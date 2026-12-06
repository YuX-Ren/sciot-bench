"""Unit tests for the 4-task Harbor wet-lab engine, container isolation, and physical forward models."""

from __future__ import annotations

import json
import unittest
from pathlib import Path

from sciot_bench.harbor_lab import PersistentLabSession, evaluate_ledger, simulate_plate_readout

ROOT = Path(__file__).resolve().parents[1]
HARBOR_TASKS_DIR = ROOT / "harbor_tasks"


def _synthetic_r01_analyzer(proto_path: Path) -> dict:
    text = proto_path.read_text(encoding="utf-8")
    if "SYNTAX_ERR" in text:
        return {"result": "not-ok", "errors": [{"detail": "Syntax error"}], "commands": []}

    commands = [
        {"commandType": "loadLabware", "status": "succeeded", "params": {"loadName": "opentrons_24_tuberack_eppendorf_1.5ml_safelock_snapcap", "location": {"slotName": "1"}}, "result": {"labwareId": "lw1", "definition": {"wells": {"A1": {"totalLiquidVolume": 1500}}, "ordering": [["A1"]]}}},
        {"commandType": "loadLabware", "status": "succeeded", "params": {"loadName": "nest_12_reservoir_15ml", "location": {"slotName": "2"}}, "result": {"labwareId": "lw2", "definition": {"wells": {"A2": {"totalLiquidVolume": 15000}}, "ordering": [["A2"]]}}},
        {"commandType": "loadLabware", "status": "succeeded", "params": {"loadName": "corning_96_wellplate_360ul_flat", "location": {"slotName": "3"}}, "result": {"labwareId": "lw3", "definition": {"wells": {"A1": {"totalLiquidVolume": 360}}, "ordering": [["A1", "B1"]]}}},
        {"commandType": "loadLabware", "status": "succeeded", "params": {"loadName": "opentrons_96_tiprack_300ul", "location": {"slotName": "5"}}, "result": {"labwareId": "lw5", "definition": {"wells": {"A1": {"totalLiquidVolume": 300}}, "ordering": [["A1", "B1"]]}}},
        {"commandType": "loadPipette", "status": "succeeded", "params": {"pipetteName": "p300_single_gen2", "mount": "right"}, "result": {"pipetteId": "pip1"}},
        {"commandType": "pickUpTip", "status": "succeeded", "params": {"pipetteId": "pip1", "labwareId": "lw5", "wellName": "A1"}},
        {"commandType": "aspirate", "status": "succeeded", "params": {"pipetteId": "pip1", "labwareId": "lw2", "wellName": "A2", "volume": 150.0}},
        {"commandType": "dispense", "status": "succeeded", "params": {"pipetteId": "pip1", "labwareId": "lw3", "wellName": "A1", "volume": 150.0, "wellLocation": {"origin": "top", "offset": {"z": -1.0}}}},
        {"commandType": "dropTip", "status": "succeeded", "params": {"pipetteId": "pip1", "labwareId": "lw5", "wellName": "A1"}},
        {"commandType": "pickUpTip", "status": "succeeded", "params": {"pipetteId": "pip1", "labwareId": "lw5", "wellName": "B1"}},
        {"commandType": "aspirate", "status": "succeeded", "params": {"pipetteId": "pip1", "labwareId": "lw1", "wellName": "A1", "volume": 50.0}},
        {"commandType": "dispense", "status": "succeeded", "params": {"pipetteId": "pip1", "labwareId": "lw3", "wellName": "A1", "volume": 50.0}},
        {"commandType": "dropTip", "status": "succeeded", "params": {"pipetteId": "pip1", "labwareId": "lw5", "wellName": "B1"}},
    ]
    return {
        "result": "ok",
        "robotType": "OT-2 Standard",
        "errors": [],
        "pipettes": [{"id": "pip1", "pipetteName": "p300_single_gen2", "mount": "right"}],
        "modules": [],
        "labware": [],
        "liquids": [],
        "commands": commands,
    }


class TestSciotHarbor4Tasks(unittest.TestCase):
    def test_exact_4_harbor_packages_zero_leak_and_zero_spoilers(self) -> None:
        task_dirs = sorted(p for p in HARBOR_TASKS_DIR.iterdir() if p.is_dir())
        self.assertEqual(
            [p.name for p in task_dirs],
            [
                "sciot-r01-reducing-assay-activity",
                "sciot-r02-kinetics-vehicle-inhibition",
                "sciot-r03-trp-quenching-ife",
                "sciot-r04-micelle-solubilization",
            ],
        )
        forbidden_hints = [
            "内滤效应",
            "inner-filter",
            "扣除游离探针",
            "cu2+",
            "还原 bca",
            "自发水解",
        ]
        for tdir in task_dirs:
            self.assertTrue((tdir / "instruction.md").is_file())
            self.assertTrue((tdir / "task.toml").is_file())
            self.assertTrue((tdir / "environment" / "docker-compose.yaml").is_file())
            self.assertTrue((tdir / "solution" / "solve.sh").is_file())
            self.assertTrue((tdir / "tests" / "test.sh").is_file())
            self.assertTrue((tdir / "tests" / "rubric.json").is_file())

            instr = (tdir / "instruction.md").read_text(encoding="utf-8")
            for phrase in forbidden_hints:
                self.assertNotIn(phrase, instr.lower(), msg=f"Leaked spoiler {phrase!r} in {tdir.name}")

            dockerfile_main = (tdir / "environment" / "Dockerfile").read_text(encoding="utf-8")
            self.assertNotIn("sidecar", dockerfile_main)
            self.assertNotIn("rubric", dockerfile_main)
            self.assertNotIn("solve", dockerfile_main)

            scenario = json.loads((tdir / "environment" / "sidecar" / "scenario.json").read_text(encoding="utf-8"))
            pub_deck = json.loads((tdir / "environment" / "public" / "deck.json").read_text(encoding="utf-8"))
            unknown_reagents = {
                r_name for r_name, r_cfg in scenario["reagents"].items() if r_cfg.get("public_conc") == "unknown"
            }
            for stock in pub_deck["initial_stocks"]:
                if stock["reagent"] in unknown_reagents:
                    self.assertEqual(stock["labeled_concentration"], "unknown")

    def test_cross_round_conservation_and_secret_hiding(self) -> None:
        r01_scen = json.loads(
            (HARBOR_TASKS_DIR / "sciot-r01-reducing-assay-activity" / "environment" / "sidecar" / "scenario.json").read_text(
                encoding="utf-8"
            )
        )
        session = PersistentLabSession(r01_scen, analyzer=_synthetic_r01_analyzer)

        bad = session.run_round("SYNTAX_ERR")
        self.assertFalse(bad["ok"])
        self.assertEqual(session.round_index, 0)
        self.assertAlmostEqual(session.wells_by_slot_well["1:A1"].total_volume_ul, 400.0)

        bad_ch = session.run_round("# valid", read_slot="3", requested_channels=["nonexistent_nm"])
        self.assertFalse(bad_ch["ok"])
        self.assertEqual(session.round_index, 0)

        res1 = session.run_round("# valid", read_slot="3", requested_channels=["abs_595_nm"])
        self.assertTrue(res1["ok"])
        self.assertEqual(res1["round_index"], 1)
        self.assertEqual(res1["tips_used_total"], 2)
        self.assertAlmostEqual(session.wells_by_slot_well["1:A1"].total_volume_ul, 350.0)
        self.assertIn("abs_595_nm", res1["readout"]["readings"][0])
        self.assertNotIn("abs_562_nm", res1["readout"]["readings"][0])

        pub = session.public_deck_status()
        wt_entry = [s for s in pub["source_wells"] if s["reagent"] == "Enzyme_WT"][0]
        self.assertEqual(wt_entry["labeled_conc"], "unknown")
        self.assertAlmostEqual(wt_entry["remaining_volume_ul"], 350.0)

    def test_dtt_bca_interference_and_nop_blocking(self) -> None:
        r01_dir = HARBOR_TASKS_DIR / "sciot-r01-reducing-assay-activity"
        r01_scen = json.loads((r01_dir / "environment" / "sidecar" / "scenario.json").read_text(encoding="utf-8"))
        rubric = json.loads((r01_dir / "tests" / "rubric.json").read_text(encoding="utf-8"))

        empty_ledger = {"finalized": False, "round_count": 0, "rounds": [], "final_wells": {}}
        out = evaluate_ledger(empty_ledger, rubric)
        self.assertEqual(out["reward_json"]["admissible"], 0)
        self.assertEqual(out["reward_json"]["reward"], 0.0)
        self.assertIn("L1", out["scorecard"]["violation_ids"])
        self.assertIn("R2", out["scorecard"]["violation_ids"])

        # 10 uL of 0.8 mg/mL Enzyme_WT (8 ug, 5 mM DTT) vs 4 uL of 2.0 mg/mL BSA_Standard (8 ug, 0 mM DTT)
        wells = {
            "A1": {"total_volume_ul": 200.0, "components_ul": {"Enzyme_WT": 10.0, "BCA_Working_Reagent": 190.0}},
            "A2": {"total_volume_ul": 200.0, "components_ul": {"BSA_Standard": 4.0, "BCA_Working_Reagent": 196.0}},
            "B1": {"total_volume_ul": 200.0, "components_ul": {"Enzyme_WT": 10.0, "Bradford_Coomassie_Reagent": 150.0, "Assay_Buffer_Tris_pH8": 40.0}},
            "B2": {"total_volume_ul": 200.0, "components_ul": {"BSA_Standard": 4.0, "Bradford_Coomassie_Reagent": 150.0, "Assay_Buffer_Tris_pH8": 46.0}},
        }
        bca = simulate_plate_readout(
            task_id="SCIOT-R01", seed=401, round_index=1, read_slot="3",
            slot_wells=wells, reagents_cfg=r01_scen["reagents"], reader_cfg=r01_scen["reader"],
            requested_channels=["abs_562_nm"],
        )
        by_bca = {r["well"]: r["abs_562_nm"] for r in bca["readings"]}
        self.assertGreater(by_bca["A1"], 1.8 * by_bca["A2"])

        brad = simulate_plate_readout(
            task_id="SCIOT-R01", seed=401, round_index=1, read_slot="3",
            slot_wells=wells, reagents_cfg=r01_scen["reagents"], reader_cfg=r01_scen["reader"],
            requested_channels=["abs_595_nm"],
        )
        by_brad = {r["well"]: r["abs_595_nm"] for r in brad["readings"]}
        self.assertAlmostEqual(by_brad["B1"], by_brad["B2"], delta=0.12)


if __name__ == "__main__":
    unittest.main()

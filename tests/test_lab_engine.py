"""Unit tests for the 4-task SciOT-Bench engine, embedded labscriptai-ot harness, and physical patches."""

from __future__ import annotations

import json
import unittest
from pathlib import Path

from sciot_bench.lab import PersistentLabSession, evaluate_ledger, resolve_labscriptai_root, simulate_plate_readout
from sciot_bench.lab.labscriptai_bridge import build_labscriptai_hardware_cache_files

ROOT = Path(__file__).resolve().parents[1]
TASKS_DIR = ROOT / "tasks"


def _synthetic_r01_analyzer(proto_path: Path) -> dict:
    text = proto_path.read_text(encoding="utf-8")
    if "SYNTAX_ERR" in text:
        return {"result": "not-ok", "errors": [{"detail": "Syntax error"}], "commands": []}
    if "READ_ONLY_SCAN" in text:
        return {
            "result": "ok",
            "robotType": "OT-2 Standard",
            "errors": [],
            "pipettes": [],
            "modules": [],
            "labware": [],
            "liquids": [],
            "commands": [
                {"id": "c1", "commandType": "loadLabware", "status": "succeeded", "params": {"loadName": "corning_96_wellplate_360ul_flat", "location": {"slotName": "3"}}, "result": {"labwareId": "lw3", "definition": {"wells": {"A1": {"totalLiquidVolume": 360}}, "ordering": [["A1", "B1"]]}}},
                {"id": "c2", "commandType": "comment", "status": "succeeded", "params": {"message": "re-read plate"}},
            ],
        }

    commands = [
        {"id": "c1", "commandType": "loadLabware", "status": "succeeded", "params": {"loadName": "opentrons_24_tuberack_eppendorf_1.5ml_safelock_snapcap", "location": {"slotName": "1"}}, "result": {"labwareId": "lw1", "definition": {"wells": {"A1": {"totalLiquidVolume": 1500}}, "ordering": [["A1"]]}}},
        {"id": "c2", "commandType": "loadLabware", "status": "succeeded", "params": {"loadName": "nest_12_reservoir_15ml", "location": {"slotName": "2"}}, "result": {"labwareId": "lw2", "definition": {"wells": {"A2": {"totalLiquidVolume": 15000}}, "ordering": [["A2"]]}}},
        {"id": "c3", "commandType": "loadLabware", "status": "succeeded", "params": {"loadName": "corning_96_wellplate_360ul_flat", "location": {"slotName": "3"}}, "result": {"labwareId": "lw3", "definition": {"wells": {"A1": {"totalLiquidVolume": 360}}, "ordering": [["A1", "B1"]]}}},
        {"id": "c4", "commandType": "loadLabware", "status": "succeeded", "params": {"loadName": "opentrons_96_tiprack_300ul", "location": {"slotName": "5"}}, "result": {"labwareId": "lw5", "definition": {"wells": {"A1": {"totalLiquidVolume": 300}}, "ordering": [["A1", "B1"]]}}},
        {"id": "c5", "commandType": "loadPipette", "status": "succeeded", "params": {"pipetteName": "p300_single_gen2", "mount": "right"}, "result": {"pipetteId": "pip1"}},
        # Attempted `loadLiquid` injection must NOT inflate physical well volumes!
        {"id": "c5b", "commandType": "loadLiquid", "status": "succeeded", "params": {"liquidId": "liq0", "labwareId": "lw1", "volumeByWell": {"A1": 999.0}}},
        {"id": "c6", "commandType": "pickUpTip", "status": "succeeded", "params": {"pipetteId": "pip1", "labwareId": "lw5", "wellName": "A1"}},
        {"id": "c7", "commandType": "aspirate", "status": "succeeded", "params": {"pipetteId": "pip1", "labwareId": "lw2", "wellName": "A2", "volume": 150.0}},
        {"id": "c8", "commandType": "dispense", "status": "succeeded", "params": {"pipetteId": "pip1", "labwareId": "lw3", "wellName": "A1", "volume": 150.0, "wellLocation": {"origin": "top", "offset": {"z": -1.0}}}},
        {"id": "c9", "commandType": "dropTip", "status": "succeeded", "params": {"pipetteId": "pip1", "labwareId": "lw5", "wellName": "A1"}},
        {"id": "c10", "commandType": "pickUpTip", "status": "succeeded", "params": {"pipetteId": "pip1", "labwareId": "lw5", "wellName": "B1"}},
        {"id": "c11", "commandType": "aspirate", "status": "succeeded", "params": {"pipetteId": "pip1", "labwareId": "lw1", "wellName": "A1", "volume": 50.0}},
        {"id": "c12", "commandType": "dispense", "status": "succeeded", "params": {"pipetteId": "pip1", "labwareId": "lw3", "wellName": "A1", "volume": 50.0}},
        {"id": "c13", "commandType": "dropTip", "status": "succeeded", "params": {"pipetteId": "pip1", "labwareId": "lw5", "wellName": "B1"}},
    ]
    return {
        "result": "ok",
        "robotType": "OT-2 Standard",
        "errors": [],
        "pipettes": [{"id": "pip1", "pipetteName": "p300_single_gen2", "mount": "right"}],
        "modules": [],
        "labware": [],
        "liquids": [{"id": "liq0", "displayName": "Enzyme_WT"}],
        "commands": commands,
    }


class TestSciotBench4Tasks(unittest.TestCase):
    def test_embedded_unmodified_labscriptai_ot_and_zero_spoilers(self) -> None:
        harness_root = resolve_labscriptai_root()
        self.assertIsNotNone(harness_root)
        self.assertEqual(harness_root, ROOT / "labscriptai-ot")
        self.assertTrue((harness_root / "AGENTS.md").is_file())
        self.assertTrue((harness_root / "servers" / "opentrons-mcp" / "index.js").is_file())
        self.assertEqual(len(list((harness_root / "skills").glob("opentrons-*"))), 7)

        task_dirs = sorted(p for p in TASKS_DIR.iterdir() if p.is_dir())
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
            "logicpass_check",
            "estimate_tip_budget",
        ]
        for tdir in task_dirs:
            task_toml = (tdir / "task.toml").read_text(encoding="utf-8")
            self.assertIn('name = "opentrons-lab"', task_toml)
            self.assertIn("/opt/labscriptai-ot/servers/opentrons-mcp/index.js", task_toml)
            self.assertIn('skills_dir = "/opt/labscriptai-ot/skills"', task_toml)
            self.assertNotIn("skills-bench", task_toml)

            instr = (tdir / "instruction.md").read_text(encoding="utf-8")
            for phrase in forbidden_hints:
                self.assertNotIn(phrase, instr.lower(), msg=f"Leaked spoiler or harness coaching {phrase!r} in {tdir.name}")

            dockerfile_main = (tdir / "environment" / "Dockerfile").read_text(encoding="utf-8")
            self.assertIn("/app/AGENTS.md", dockerfile_main)
            self.assertIn("COPY lab-cli /usr/local/bin/lab-cli", dockerfile_main)
            self.assertIn("rm -rf /opt/sciot-runtime", dockerfile_main)
            self.assertIn("/usr/local/lib/python3.12/site-packages/sciot*", dockerfile_main)
            self.assertNotIn("sidecar", dockerfile_main)
            self.assertNotIn("rubric", dockerfile_main)
            self.assertTrue((tdir / "environment" / "lab-cli").is_file())

            scenario = json.loads((tdir / "environment" / "sidecar" / "scenario.json").read_text(encoding="utf-8"))
            self.assertFalse(scenario["reader"].get("allow_plate_swap", True))
            cache_files = build_labscriptai_hardware_cache_files(scenario["hardware"])
            self.assertIn("robot-connection.json", cache_files)

    def test_load_liquid_noop_and_cross_round_aging_and_no_plate_swap(self) -> None:
        r01_scen = json.loads(
            (TASKS_DIR / "sciot-r01-reducing-assay-activity" / "environment" / "sidecar" / "scenario.json").read_text(
                encoding="utf-8"
            )
        )
        session = PersistentLabSession(r01_scen, analyzer=_synthetic_r01_analyzer)

        swap_err = session.run_round("# valid", read_slot="3", clear_read_slot_after=True)
        self.assertFalse(swap_err["ok"])
        self.assertEqual(swap_err["error"], "plate_swap_unavailable")

        res1 = session.run_round("# valid", read_slot="3", requested_channels=["abs_595_nm"])
        self.assertTrue(res1["ok"])
        # Initial 110.0 uL minus 50.0 uL = 60.0 uL (`loadLiquid: 999.0` must be completely ignored!)
        self.assertAlmostEqual(session.wells_by_slot_well["1:A1"].total_volume_ul, 60.0)
        fresh_595 = res1["readout"]["readings"][0]["abs_595_nm"]

        # Re-reading the old reacted well in Round 2 triggers reaction aging
        res_aged = session.run_round("READ_ONLY_SCAN", read_slot="3", requested_channels=["abs_595_nm"])
        self.assertTrue(res_aged["ok"])
        self.assertEqual(session.rounds[-1]["measured_slot_wells"]["A1"]["age_rounds"], 1)
        self.assertNotEqual(res_aged["readout"]["readings"][0]["abs_595_nm"], fresh_595)

    def test_bidirectional_dtt_sds_interference_and_viscous_mixing(self) -> None:
        r01_scen = json.loads(
            (TASKS_DIR / "sciot-r01-reducing-assay-activity" / "environment" / "sidecar" / "scenario.json").read_text(encoding="utf-8")
        )
        # 8 ug protein across all wells: Enzyme_WT (10 uL * 0.8, 5 mM DTT), Enzyme_Mut (3.64 uL * 2.2, 0.25% SDS), BSA (4 uL * 2.0)
        wells = {
            "A1": {"total_volume_ul": 200.0, "components_ul": {"Enzyme_WT": 10.0, "BCA_Working_Reagent": 190.0}},
            "A2": {"total_volume_ul": 200.0, "components_ul": {"BSA_Standard": 4.0, "BCA_Working_Reagent": 196.0}},
            "B1": {"total_volume_ul": 200.0, "components_ul": {"Enzyme_Mut": 16.0, "Bradford_Coomassie_Reagent": 150.0, "Assay_Buffer_Tris_pH8": 34.0}},
            "B2": {"total_volume_ul": 200.0, "components_ul": {"BSA_Standard": 17.6, "Bradford_Coomassie_Reagent": 150.0, "Assay_Buffer_Tris_pH8": 32.4}},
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
        # SDS in Enzyme_Mut strongly depresses Bradford signal relative to equal-mass BSA
        self.assertLess(by_brad["B1"], 0.65 * by_brad["B2"])

        # Viscous Polymer_P unmixed vs mixed signal in SCIOT-R04
        r04_scen = json.loads(
            (TASKS_DIR / "sciot-r04-micelle-solubilization" / "environment" / "sidecar" / "scenario.json").read_text(encoding="utf-8")
        )
        comps = {"Polymer_P": 52.0, "Surfactant_S": 36.0, "NaCl_Salt": 26.0, "NileRed_Probe_10X": 20.0, "DI_Water": 66.0}
        ro_r04 = simulate_plate_readout(
            task_id="SCIOT-R04", seed=404, round_index=1, read_slot="2",
            slot_wells={
                "A1": {"total_volume_ul": 200.0, "components_ul": comps, "mix_events": 0},
                "A1_mixed": {"total_volume_ul": 200.0, "components_ul": comps, "mix_events": 3},
            },
            reagents_cfg=r04_scen["reagents"],
            reader_cfg=r04_scen["reader"],
            requested_channels=["fl_550_635_rfu"],
        )
        by_r04 = {r["well"]: r["fl_550_635_rfu"] for r in ro_r04["readings"]}
        self.assertGreater(by_r04["A1_mixed"], by_r04["A1"])


if __name__ == "__main__":
    unittest.main()

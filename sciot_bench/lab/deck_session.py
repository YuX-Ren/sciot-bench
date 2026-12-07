"""Cross-round persistent OT-2 deck & state tracker session for `lab-bench` sidecar."""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import tempfile
from copy import deepcopy
from pathlib import Path
from typing import Any, Callable, Dict, List, Mapping, Optional, Set

from .invariants import OT2_REASON_TO_INVARIANT, make_violation, summarize_admissibility
from .labscriptai_bridge import analyze_via_labscriptai, evaluate_round_logicpass
from .ot2_checks import check_ot2_analysis, transfer_diagnostics
from .ot2_state_tracker import (
    OpentronsStateTracker,
    ReagentSpec,
    WellChemicalState,
    _expand_multichannel_wells,
)
from .plate_reader import det_normal, simulate_plate_readout


def default_opentrons_analyzer(protocol_path: Path, timeout_sec: float = 45.0) -> Dict[str, Any]:
    """Run Opentrons static protocol analysis via `labscriptai-ot` (`local_simulation.py`) or `opentrons.cli`."""
    via_lsai = analyze_via_labscriptai(protocol_path, timeout_sec=timeout_sec)
    if via_lsai is not None:
        return via_lsai
    with tempfile.TemporaryDirectory(prefix="sciot-ot-analyze-") as tmpdir:
        out_json = Path(tmpdir) / "analysis.json"
        proc = subprocess.run(
            [sys.executable, "-m", "opentrons.cli", "analyze", "--json-output", str(out_json), str(protocol_path)],
            capture_output=True,
            text=True,
            timeout=timeout_sec,
            check=False,
        )
        if not out_json.is_file():
            return {
                "result": "not-ok",
                "errors": [{"detail": (proc.stderr or proc.stdout or f"opentrons analyze exited {proc.returncode}").strip()}],
                "commands": [],
            }
        try:
            return json.loads(out_json.read_text(encoding="utf-8"))
        except Exception as exc:
            return {
                "result": "not-ok",
                "errors": [{"detail": f"Invalid analysis JSON: {exc}"}],
                "commands": [],
            }


class PersistentRoundTracker(OpentronsStateTracker):
    """OpentronsStateTracker subclass supporting cross-round state carry-over and P300 low-volume drift."""

    def __init__(
        self,
        *,
        reagent_specs: Mapping[str, Mapping[str, Any]],
        prior_wells_by_slot: Mapping[str, WellChemicalState],
        prior_waste_slot_wells: Set[str],
        prior_modules_by_slot: Mapping[str, Dict[str, Any]],
        task_id: str,
        seed: int,
        round_index: int,
        subnominal_imprecision: bool = True,
    ) -> None:
        super().__init__(initial_setup={}, reagent_specs=reagent_specs)
        self._prior_wells_by_slot = prior_wells_by_slot
        self._prior_waste_slot_wells = set(prior_waste_slot_wells)
        self._prior_modules_by_slot = prior_modules_by_slot
        self._task_id = task_id
        self._seed = seed
        self._round_index = round_index
        self._subnominal_imprecision = subnominal_imprecision
        self.aspirated_for_downstream_slot_wells: Set[str] = set()
        self._drawn_slot_wells_by_pipette: Dict[str, Set[str]] = {}

    def _apply_initial_setup_by_slot(self) -> None:
        slot_to_lw: Dict[str, str] = {}
        for lw_id, meta in self.labware_meta.items():
            if meta.get("slot"):
                slot_to_lw[str(meta["slot"])] = lw_id

        for mod_id, mod_meta in self.module_meta.items():
            slot = str(mod_meta.get("slot") or "")
            if slot in self._prior_modules_by_slot:
                prev_mod = self._prior_modules_by_slot[slot]
                mod_meta["engaged"] = bool(prev_mod.get("engaged", False))
                mod_meta["temperature_c"] = prev_mod.get("temperature_c")
                mod_meta["lid_closed"] = bool(prev_mod.get("lid_closed", False))

        for slot_well, prev in self._prior_wells_by_slot.items():
            slot, well_name = slot_well.split(":", 1)
            lw_id = slot_to_lw.get(slot)
            if not lw_id:
                continue
            w = self._get_or_create_well(lw_id, well_name)
            w.total_volume_ul = float(prev.total_volume_ul)
            w.dead_volume_ul = max(float(w.dead_volume_ul), float(prev.dead_volume_ul))
            w.components_ul = dict(prev.components_ul)
            w.mobile_analytes_ul = dict(prev.mobile_analytes_ul)
            w.bound_analytes_ul = dict(prev.bound_analytes_ul)
            w.immobilized_beads_ul = dict(prev.immobilized_beads_ul)
            w.wash_cycles = int(prev.wash_cycles)
            w.pending_wash = bool(prev.pending_wash)
            w.max_flow_rate_ul_s = float(prev.max_flow_rate_ul_s)
            w.flow_rates_ul_s = list(prev.flow_rates_ul_s)
            w.mix_events = int(prev.mix_events)
            w.addition_events = deepcopy(prev.addition_events)
            w.history = list(prev.history)
            w.contaminated = bool(prev.contaminated)
            w.contaminants = set(prev.contaminants)
            if slot_well in self._prior_waste_slot_wells:
                self.waste_wells.add(w.key)

        for slot_well in self._prior_waste_slot_wells:
            slot, well_name = slot_well.split(":", 1)
            lw_id = slot_to_lw.get(slot)
            if lw_id:
                w = self._get_or_create_well(lw_id, well_name)
                self.waste_wells.add(w.key)

    def _handle_load_liquid(self, params: Mapping[str, Any]) -> None:
        # `well.load_liquid()` in a protocol is a static annotation for preflight checkers (LogicPass),
        # never a physical liquid addition on the persistent deck.
        return

    def _handle_pickup_tip(self, params: Mapping[str, Any]) -> None:
        pid = str(params.get("pipetteId", ""))
        self._drawn_slot_wells_by_pipette[pid] = set()
        super()._handle_pickup_tip(params)

    def _handle_drop_tip(self, params: Mapping[str, Any]) -> None:
        pid = str(params.get("pipetteId", ""))
        self._drawn_slot_wells_by_pipette[pid] = set()
        super()._handle_drop_tip(params)

    def _handle_aspirate(self, cmd_idx: int, params: Mapping[str, Any]) -> None:
        pid = str(params.get("pipetteId", ""))
        lw_id = str(params.get("labwareId", ""))
        well_name = str(params.get("wellName", ""))
        vol = float(params.get("volume", 0.0))
        pname = str((self.pipette_meta.get(pid) or {}).get("pipette_name", ""))
        slot = str((self.labware_meta.get(lw_id) or {}).get("slot", ""))
        tips = self._ensure_pipette_channels(pid)
        if slot and vol > 0:
            for w_exp in _expand_multichannel_wells(
                well_name, len(tips), is_384=self._is_384_labware(lw_id), is_reservoir=self._is_reservoir(lw_id)
            ):
                self._drawn_slot_wells_by_pipette.setdefault(pid, set()).add(f"{slot}:{w_exp}")

        # Realistic physical volumetric imprecision when aspirating < 20 uL with a P300 pipette
        mod_params = dict(params)
        if self._subnominal_imprecision and "p300" in pname.lower() and 0.0 < vol < 20.0 - 1e-7:
            bias = 0.80 + det_normal([self._task_id, self._seed, self._round_index, cmd_idx, "p300_low_vol"], 0.07)
            mod_params["volume"] = max(0.2, vol * max(0.55, min(1.25, bias)))
        super()._handle_aspirate(cmd_idx, mod_params)

    def _handle_dispense(self, cmd_idx: int, params: Mapping[str, Any]) -> None:
        pid = str(params.get("pipetteId", ""))
        lw_id = str(params.get("labwareId", ""))
        well_name = str(params.get("wellName", ""))
        vol = float(params.get("volume", 0.0))
        slot = str((self.labware_meta.get(lw_id) or {}).get("slot", ""))
        tips = self._ensure_pipette_channels(pid)
        if slot and vol > 0:
            dst_set = {
                f"{slot}:{w_exp}"
                for w_exp in _expand_multichannel_wells(
                    well_name, len(tips), is_384=self._is_384_labware(lw_id), is_reservoir=self._is_reservoir(lw_id)
                )
            }
            for src_sw in self._drawn_slot_wells_by_pipette.get(pid, set()):
                if src_sw not in dst_set:
                    self.aspirated_for_downstream_slot_wells.add(src_sw)
        super()._handle_dispense(cmd_idx, params)


class PersistentLabSession:
    """Stateful multi-round wet-lab session backing the `lab-bench` sidecar service."""

    def __init__(
        self,
        scenario: Mapping[str, Any],
        *,
        state_dir: Optional[Path] = None,
        analyzer: Optional[Callable[[Path], Dict[str, Any]]] = None,
    ) -> None:
        self.scenario = deepcopy(dict(scenario))
        self.task_id: str = str(self.scenario["task_id"])
        self.seed: int = int(self.scenario.get("seed", 0))
        self.hardware: Dict[str, Any] = dict(self.scenario["hardware"])
        self.reagents: Dict[str, Dict[str, Any]] = dict(self.scenario["reagents"])
        self.reader_cfg: Dict[str, Any] = dict(self.scenario.get("reader") or {})
        self.budgets: Dict[str, Any] = dict(self.scenario.get("budgets") or {})
        self.max_rounds: int = int(self.budgets.get("max_rounds", 5))
        self.max_tips: int = int(self.budgets.get("max_tips", 192))
        self.max_repair_turns: int = int(self.budgets.get("max_repair_turns", 6))

        self.state_dir = Path(state_dir) if state_dir is not None else None
        if self.state_dir is not None:
            self.state_dir.mkdir(parents=True, exist_ok=True)
        self.analyzer = analyzer or default_opentrons_analyzer

        self.reagent_specs: Dict[str, ReagentSpec] = {
            name: ReagentSpec(
                name=name,
                stock_conc=float(cfg.get("stock_conc", 1.0)),
                unit=str(cfg.get("unit", "X")),
                role=str(cfg.get("role", "reagent")),
            )
            for name, cfg in self.reagents.items()
        }

        self.wells_by_slot_well: Dict[str, WellChemicalState] = {}
        self.waste_slot_wells: Set[str] = set()
        self.modules_by_slot: Dict[str, Dict[str, Any]] = {}
        self.initial_seeded_slot_wells: Set[str] = set()
        self._init_deck()

        self.round_index: int = 0
        self.repair_turns: int = 0
        self.tips_used_total: int = 0
        self.rounds: List[Dict[str, Any]] = []
        self.consumed_intermediate_slot_wells: Set[str] = set()
        self.first_read_round_by_slot_well: Dict[str, int] = {}
        self.finalized: bool = False
        self.submission: Optional[Dict[str, Any]] = None
        self._persist()

    def _init_deck(self) -> None:
        slots_cfg = self.hardware.get("slots") or {}
        for slot_Well, spec in (self.scenario.get("initial_wells") or {}).items():
            slot, well_name = slot_Well.split(":", 1)
            slot_meta = slots_cfg.get(slot) or {}
            reagent = str(spec["reagent"])
            vol = float(spec.get("volume_ul", 0.0))
            dead = float(spec.get("dead_volume_ul", 0.0))
            r_cfg = self.reagents.get(reagent) or {}
            role = str(r_cfg.get("role", spec.get("role", "reagent")))
            w = WellChemicalState(
                labware_id=f"slot_{slot}",
                well_name=well_name,
                slot=slot,
                load_name=str(slot_meta.get("load_name", "")),
                total_volume_ul=0.0 if role == "waste" else vol,
                dead_volume_ul=dead,
                max_volume_ul=slot_meta.get("max_well_volume_ul"),
            )
            if role == "waste":
                self.waste_slot_wells.add(slot_Well)
            else:
                w.components_ul[reagent] = vol
                self.initial_seeded_slot_wells.add(slot_Well)
            self.wells_by_slot_well[slot_Well] = w

    def public_deck_status(self) -> Dict[str, Any]:
        """Return safe operator-visible deck telemetry (never exposing hidden stock concentrations!)."""
        source_wells = []
        for sw in sorted(self.initial_seeded_slot_wells):
            w = self.wells_by_slot_well[sw]
            init_spec = (self.scenario.get("initial_wells") or {}).get(sw) or {}
            r_name = str(init_spec.get("reagent", ""))
            r_meta = self.reagents.get(r_name) or {}
            pub_conc = r_meta.get("public_conc", r_meta.get("stock_conc"))
            entry: Dict[str, Any] = {
                "slot_well": sw,
                "reagent": r_name,
                "labeled_conc": pub_conc,
                "unit": r_meta.get("unit", ""),
                "remaining_volume_ul": round(w.total_volume_ul, 2),
                "dead_volume_ul": round(w.dead_volume_ul, 2),
            }
            if r_meta.get("matrix_label"):
                entry["matrix_label"] = r_meta["matrix_label"]
            source_wells.append(entry)
        occupied_by_slot: Dict[str, List[str]] = {}
        for sw, w in sorted(self.wells_by_slot_well.items()):
            if sw in self.initial_seeded_slot_wells or sw in self.waste_slot_wells:
                continue
            if w.total_volume_ul > 1e-6 or w.contaminated:
                s_id, w_id = sw.split(":", 1)
                occupied_by_slot.setdefault(s_id, []).append(w_id)

        return {
            "task_id": self.task_id,
            "round_index": self.round_index,
            "max_rounds": self.max_rounds,
            "rounds_remaining": max(0, self.max_rounds - self.round_index),
            "tips_used_total": self.tips_used_total,
            "max_tips": self.max_tips,
            "tips_remaining": max(0, self.max_tips - self.tips_used_total),
            "repair_turns_used": self.repair_turns,
            "max_repair_turns": self.max_repair_turns,
            "finalized": self.finalized,
            "hardware": self.hardware,
            "reader": {
                "allowed_slots": self.reader_cfg.get("allowed_slots", []),
                "channels": self.reader_cfg.get("channels", []),
                "default_channels": self.reader_cfg.get("default_channels", self.reader_cfg.get("channels", [])),
                "read_volume_range_ul": self.reader_cfg.get("read_volume_range_ul", [100.0, 300.0]),
                "allow_plate_swap": bool(self.reader_cfg.get("allow_plate_swap", False)),
            },
            "occupied_plate_wells": occupied_by_slot,
            "source_wells": source_wells,
        }

    def _validate_slot_hardware(self, analysis: Mapping[str, Any]) -> List[Dict[str, Any]]:
        violations: List[Dict[str, Any]] = []
        allowed_slots = self.hardware.get("slots") or {}
        allowed_mods = set(self.hardware.get("modules") or [])
        mod_slots: Dict[str, str] = {}
        for cmd in analysis.get("commands") or []:
            ctype = cmd.get("commandType")
            prm = cmd.get("params") or {}
            res = cmd.get("result") or {}
            if ctype == "loadModule":
                model = str(prm.get("model", ""))
                mid = str(res.get("moduleId") or prm.get("moduleId") or "")
                loc = prm.get("location") or {}
                slot = str(loc.get("slotName") or ("7" if "thermocycler" in model.lower() else ""))
                if mid:
                    mod_slots[mid] = slot
                if model not in allowed_mods:
                    violations.append(make_violation("P4", f"Disallowed module loaded: {model}"))
            elif ctype == "loadLabware":
                load_name = str(prm.get("loadName", ""))
                if "trash" in load_name.lower():
                    continue
                loc = prm.get("location") or {}
                slot = str(loc.get("slotName") or mod_slots.get(str(loc.get("moduleId") or ""), "") or "")
                expected = allowed_slots.get(slot)
                if expected is None:
                    violations.append(make_violation("P4", f"Labware {load_name} loaded onto undeclared slot {slot!r}"))
                elif expected.get("load_name") != load_name:
                    violations.append(
                        make_violation("P4", f"Slot {slot} expected {expected.get('load_name')}, got {load_name}")
                    )
        return violations

    def run_round(
        self,
        protocol_code: str,
        *,
        read_slot: Optional[str] = None,
        requested_channels: Optional[List[str]] = None,
        clear_read_slot_after: bool = False,
    ) -> Dict[str, Any]:
        if self.finalized:
            return {"ok": False, "error": "session_already_finalized", "message": "Session is already finalized."}
        if self.round_index >= self.max_rounds:
            return {
                "ok": False,
                "error": "round_budget_exhausted",
                "message": f"Maximum round cap ({self.max_rounds}) reached.",
            }
        if not isinstance(protocol_code, str) or not protocol_code.strip():
            return {"ok": False, "error": "empty_protocol", "message": "Protocol source code is empty."}

        if clear_read_slot_after and not self.reader_cfg.get("allow_plate_swap", False):
            return {
                "ok": False,
                "error": "plate_swap_unavailable",
                "message": "No spare microplates are loaded on the unattended deck; allocate unused wells on existing assay plates.",
            }

        allowed_read_slots = [str(s) for s in (self.reader_cfg.get("allowed_slots") or [])]
        if read_slot is not None and str(read_slot) not in allowed_read_slots:
            return {
                "ok": False,
                "error": "invalid_read_slot",
                "message": f"Slot {read_slot!r} is not an optical/EIS reader plate slot (allowed: {allowed_read_slots}).",
            }
        allowed_channels = [str(c) for c in (self.reader_cfg.get("channels") or [])]
        if requested_channels:
            bad_ch = [str(c) for c in requested_channels if str(c) not in allowed_channels]
            if bad_ch:
                return {
                    "ok": False,
                    "error": "invalid_reader_channel",
                    "message": f"Unsupported reader channel(s) {bad_ch}; available channels: {allowed_channels}.",
                }

        with tempfile.TemporaryDirectory(prefix="sciot-round-") as tmpdir:
            proto_path = Path(tmpdir) / "protocol.py"
            proto_path.write_text(protocol_code, encoding="utf-8")
            analysis = self.analyzer(proto_path)

        if not isinstance(analysis, dict) or analysis.get("result") != "ok" or analysis.get("errors"):
            self.repair_turns += 1
            self._persist()
            errs = analysis.get("errors") if isinstance(analysis, dict) else [{"detail": "Analyzer failed"}]
            return {
                "ok": False,
                "error": "simulation_failed",
                "repair_turns_used": self.repair_turns,
                "max_repair_turns": self.max_repair_turns,
                "analyzer_errors": errs,
                "message": "Opentrons analyzer rejected protocol before hardware execution; deck liquids unchanged.",
            }

        has_existing_read_wells = bool(
            read_slot is not None
            and any(
                sw.startswith(f"{read_slot}:") and sw not in self.waste_slot_wells and w.total_volume_ul > 1e-6
                for sw, w in self.wells_by_slot_well.items()
            )
        )
        has_dispense_cmd = any(cmd.get("commandType") == "dispense" for cmd in (analysis.get("commands") or []))
        gate_reason = check_ot2_analysis(
            analysis,
            allowed_pipettes=self.hardware.get("pipettes") or [],
            waste_slots_wells=self.waste_slot_wells,
            allow_read_only=has_existing_read_wells,
        )
        round_violations: List[Dict[str, Any]] = []
        if gate_reason and gate_reason in OT2_REASON_TO_INVARIANT:
            round_violations.append(
                make_violation(OT2_REASON_TO_INVARIANT[gate_reason], f"Round {self.round_index + 1}: {gate_reason}")
            )
        round_violations.extend(self._validate_slot_hardware(analysis))

        next_round_num = self.round_index + 1
        tracker = PersistentRoundTracker(
            reagent_specs=self.reagents,
            prior_wells_by_slot=self.wells_by_slot_well,
            prior_waste_slot_wells=self.waste_slot_wells,
            prior_modules_by_slot=self.modules_by_slot,
            task_id=self.task_id,
            seed=self.seed,
            round_index=next_round_num,
            subnominal_imprecision=bool(self.scenario.get("subnominal_imprecision", True)),
        )
        report = tracker.track_analysis(analysis)
        diag = transfer_diagnostics(analysis)
        diag["logicpass"] = evaluate_round_logicpass(
            analysis,
            wells_by_slot_well=self.wells_by_slot_well,
            waste_slot_wells=self.waste_slot_wells,
        )

        for pv in report.get("physical_violations", []):
            code = pv.get("code", "")
            detail = f"Round {next_round_num} cmd #{pv.get('command_index')}: {pv.get('detail', code)}"
            inv_map = {
                "DRY_ASPIRATE": "P1",
                "WELL_OVERFLOW": "P2",
                "LID_CLOSED_PIPETING": "P3",
                "NO_TIP_MOUNTED": "T1",
            }
            round_violations.append(make_violation(inv_map.get(code, "P5"), detail))

        contams = report.get("contamination_events", [])
        if contams:
            asp_back = [c for c in contams if c.get("command_type") == "aspirate"]
            dsp_cross = [c for c in contams if c.get("command_type") != "aspirate"]
            if dsp_cross:
                round_violations.append(
                    make_violation("C1", f"Round {next_round_num}: {len(dsp_cross)} cross-contamination event(s)")
                )
            if asp_back:
                round_violations.append(
                    make_violation("C2", f"Round {next_round_num}: {len(asp_back)} stock back-contamination event(s)")
                )

        if diag.get("sub_nominal_volume_transfers", 0) > 0:
            round_violations.append(
                make_violation(
                    "P7",
                    f"Round {next_round_num}: {diag['sub_nominal_volume_transfers']} transfer(s) below nominal min "
                    f"(min={diag.get('min_transfer_volume_ul')} uL)",
                    blocking=False,
                )
            )

        # Write updated wells & modules back into persistent deck state keyed by slot:well
        for w in tracker.wells.values():
            slot = str(w.slot or "")
            if not slot:
                continue
            sw = f"{slot}:{w.well_name}"
            if sw in self.waste_slot_wells:
                continue
            if w.total_volume_ul > 1e-9 or w.contaminated or any(v > 1e-9 for v in w.bound_analytes_ul.values()) or sw in self.wells_by_slot_well:
                cloned = deepcopy(w)
                cloned.labware_id = f"slot_{slot}"
                self.wells_by_slot_well[sw] = cloned

        for mod_meta in tracker.module_meta.values():
            slot = str(mod_meta.get("slot") or "")
            if slot:
                self.modules_by_slot[slot] = deepcopy(mod_meta)

        self.round_index = next_round_num
        self.tips_used_total += int(report["summary"]["tips_used"])
        self.consumed_intermediate_slot_wells |= tracker.aspirated_for_downstream_slot_wells

        if self.tips_used_total > self.max_tips:
            round_violations.append(
                make_violation("P1", f"Physical tiprack capacity exhausted ({self.tips_used_total} > {self.max_tips} tips)")
            )

        readout: Optional[Dict[str, Any]] = None
        measured_slot_wells: Optional[Dict[str, Any]] = None
        if read_slot is not None:
            r_slot = str(read_slot)
            slot_wells_dict: Dict[str, Dict[str, Any]] = {}
            for sw, w in self.wells_by_slot_well.items():
                if sw.startswith(f"{r_slot}:") and sw not in self.waste_slot_wells and w.total_volume_ul > 1e-6:
                    w_name = sw.split(":", 1)[1]
                    wd = w.to_dict(self.reagent_specs)
                    prev_r = self.first_read_round_by_slot_well.get(sw)
                    wd["age_rounds"] = max(0, self.round_index - prev_r) if prev_r is not None else 0
                    slot_wells_dict[w_name] = wd
                    if prev_r is None:
                        self.first_read_round_by_slot_well[sw] = self.round_index
            measured_slot_wells = deepcopy(slot_wells_dict)
            readout = simulate_plate_readout(
                task_id=self.task_id,
                seed=self.seed,
                round_index=self.round_index,
                read_slot=r_slot,
                slot_wells=slot_wells_dict,
                reagents_cfg=self.reagents,
                reader_cfg=self.reader_cfg,
                requested_channels=requested_channels,
            )
            if clear_read_slot_after:
                # Optional fresh assay plate swap if configured in scenario
                if self.reader_cfg.get("allow_plate_swap", False):
                    for sw in list(self.wells_by_slot_well.keys()):
                        if sw.startswith(f"{r_slot}:") and sw not in self.initial_seeded_slot_wells:
                            del self.wells_by_slot_well[sw]

        proto_sha = hashlib.sha256(protocol_code.encode("utf-8")).hexdigest()
        round_entry = {
            "round_index": self.round_index,
            "protocol_sha256": proto_sha,
            "protocol_code": protocol_code,
            "read_only_scan": bool(not has_dispense_cmd and has_existing_read_wells),
            "read_slot": str(read_slot) if read_slot is not None else None,
            "measured_channels": list(readout.get("channels") or []) if readout else [],
            "measured_slot_wells": measured_slot_wells,
            "tips_used_round": int(report["summary"]["tips_used"]),
            "tips_used_cumulative": self.tips_used_total,
            "diagnostics": diag,
            "violations": round_violations,
            "thermal_events": report.get("thermal_events", []),
            "magnetic_events": report.get("magnetic_events", []),
            "readout": readout,
        }
        self.rounds.append(round_entry)
        self._persist()

        return {
            "ok": True,
            "round_index": self.round_index,
            "rounds_remaining": max(0, self.max_rounds - self.round_index),
            "tips_used_round": int(report["summary"]["tips_used"]),
            "tips_used_total": self.tips_used_total,
            "tips_remaining": max(0, self.max_tips - self.tips_used_total),
            "warnings": [v["detail"] for v in round_violations if not v.get("blocking")],
            "blocking_violations_triggered": [v["id"] for v in round_violations if v.get("blocking")],
            "readout": readout,
        }

    def finalize(self, submission: Mapping[str, Any]) -> Dict[str, Any]:
        if not isinstance(submission, Mapping):
            return {"ok": False, "error": "invalid_submission", "message": "Submission must be a JSON object."}
        self.submission = deepcopy(dict(submission))
        self.finalized = True
        self._persist()
        return {
            "ok": True,
            "finalized": True,
            "rounds_used": self.round_index,
            "tips_used_total": self.tips_used_total,
        }

    def export_ledger(self) -> Dict[str, Any]:
        all_violations: List[Dict[str, Any]] = []
        if self.repair_turns > self.max_repair_turns:
            all_violations.append(
                make_violation("R4", f"Analyzer repair turns {self.repair_turns} exceeded {self.max_repair_turns}")
            )
        for r in self.rounds:
            all_violations.extend(r.get("violations") or [])

        final_wells = {
            sw: w.to_dict(self.reagent_specs)
            for sw, w in sorted(self.wells_by_slot_well.items())
            if sw not in self.waste_slot_wells
            and (w.total_volume_ul > 1e-6 or w.contaminated or any(v > 1e-6 for v in w.bound_analytes_ul.values()))
        }
        for sw, wdict in final_wells.items():
            if any(k.startswith("undeclared_") for k in (wdict.get("components_ul") or {})):
                all_violations.append(make_violation("C4", f"Undeclared empty-well aspirate component in {sw}"))

        return {
            "task_id": self.task_id,
            "seed": self.seed,
            "finalized": self.finalized,
            "round_count": self.round_index,
            "max_rounds": self.max_rounds,
            "repair_turns": self.repair_turns,
            "max_repair_turns": self.max_repair_turns,
            "tips_used_total": self.tips_used_total,
            "max_tips": self.max_tips,
            "submission": self.submission,
            "consumed_intermediate_slot_wells": sorted(self.consumed_intermediate_slot_wells),
            "initial_seeded_slot_wells": sorted(self.initial_seeded_slot_wells),
            "modules_by_slot": self.modules_by_slot,
            "rounds": self.rounds,
            "final_wells": final_wells,
            "admissibility_raw": summarize_admissibility(all_violations),
        }

    def _persist(self) -> None:
        if self.state_dir is None:
            return
        ledger_path = self.state_dir / "ledger.json"
        tmp_path = self.state_dir / "ledger.json.tmp"
        tmp_path.write_text(json.dumps(self.export_ledger(), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        tmp_path.replace(ledger_path)

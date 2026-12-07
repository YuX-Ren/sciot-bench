#!/usr/bin/env python3
"""Bundled Sim-and-Real Opentrons State Tracker for SciOT-Bench.

Reconstructs per-well liquid volumes, dissolved/solid-phase macromolecule
recovery (magnetic bead binding, washing, and elution), multichannel trough
conservation, module temperature/magnetic/thermocycler states, reagent-level
shear flow rates, tip usage, and cross-contamination events from Opentrons
Protocol Engine `analysis.json` outputs.
"""

from __future__ import annotations

import argparse
import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Tuple

ROWS_8 = ["A", "B", "C", "D", "E", "F", "G", "H"]
ROWS_16 = [chr(ord("A") + i) for i in range(16)]


def _parse_well_coord(well_name: str) -> Optional[Tuple[str, int]]:
    match = re.match(r"^([A-Za-z]+)(\d+)$", well_name.strip())
    if not match:
        return None
    return match.group(1).upper(), int(match.group(2))


def _expand_multichannel_wells(
    well_name: str, channels: int, *, is_384: bool = False, is_reservoir: bool = False
) -> List[str]:
    if channels <= 1:
        return [well_name]
    if is_reservoir:
        # All nozzles of an 8-channel pipette dip into the same reservoir trough.
        return [well_name] * channels
    parsed = _parse_well_coord(well_name)
    if not parsed:
        return [well_name]
    row, col = parsed
    if channels == 8:
        if is_384:
            start_idx = ROWS_16.index(row) if row in ROWS_16 else 0
            return [
                f"{ROWS_16[start_idx + 2 * i]}{col}"
                for i in range(8)
                if start_idx + 2 * i < len(ROWS_16)
            ]
        return [f"{r}{col}" for r in ROWS_8]
    if channels == 96:
        return [f"{r}{c}" for c in range(1, 13) for r in ROWS_8]
    return [well_name]


@dataclass
class ReagentSpec:
    name: str
    stock_conc: float = 1.0
    unit: str = "X"
    role: str = "reagent"  # reagent | buffer | sample | beads | media | diluent | water | wash | eluent | waste


@dataclass
class WellChemicalState:
    labware_id: str
    well_name: str
    slot: str = ""
    load_name: str = ""
    total_volume_ul: float = 0.0
    dead_volume_ul: float = 0.0
    max_volume_ul: Optional[float] = None
    components_ul: Dict[str, float] = field(default_factory=dict)
    # Macromolecule stock-equivalents tracked across solid-phase bead capture/elution
    mobile_analytes_ul: Dict[str, float] = field(default_factory=dict)
    bound_analytes_ul: Dict[str, float] = field(default_factory=dict)
    immobilized_beads_ul: Dict[str, float] = field(default_factory=dict)
    wash_cycles: int = 0
    pending_wash: bool = False
    max_flow_rate_ul_s: float = 0.0
    flow_rates_ul_s: List[float] = field(default_factory=list)
    mix_events: int = 0
    addition_events: List[Dict[str, Any]] = field(default_factory=list)
    history: List[str] = field(default_factory=list)
    contaminated: bool = False
    contaminants: set = field(default_factory=set)

    @property
    def key(self) -> str:
        return f"{self.labware_id}:{self.well_name}"

    def concentrations(self, reagent_specs: Mapping[str, ReagentSpec]) -> Dict[str, Dict[str, Any]]:
        if self.total_volume_ul <= 1e-9:
            return {}
        out: Dict[str, Dict[str, Any]] = {}
        combined = dict(self.components_ul)
        for name, stock_vol in self.mobile_analytes_ul.items():
            if stock_vol > 1e-9 and combined.get(name, 0.0) <= 1e-9:
                combined[name] = stock_vol
        for comp, stock_vol in combined.items():
            if stock_vol <= 1e-9 or comp == "_bead_supernatant":
                continue
            spec = reagent_specs.get(comp, ReagentSpec(name=comp))
            frac = stock_vol / self.total_volume_ul
            out[comp] = {
                "value": round(frac * spec.stock_conc, 6),
                "unit": spec.unit,
                "volume_fraction": round(frac, 6),
                "stock_volume_ul": round(stock_vol, 4),
            }
        return out

    def to_dict(self, reagent_specs: Mapping[str, ReagentSpec]) -> Dict[str, Any]:
        visible_components = {
            k: round(v, 4)
            for k, v in self.components_ul.items()
            if v > 1e-9 and k != "_bead_supernatant"
        }
        for name, stock_vol in self.mobile_analytes_ul.items():
            if stock_vol > 1e-9 and name not in visible_components:
                visible_components[name] = round(stock_vol, 4)
        base: Dict[str, Any] = {
            "labware_id": self.labware_id,
            "slot": self.slot,
            "load_name": self.load_name,
            "well": self.well_name,
            "total_volume_ul": round(self.total_volume_ul, 4),
            "components_ul": visible_components,
            "concentrations": self.concentrations(reagent_specs),
            "max_flow_rate_ul_s": round(self.max_flow_rate_ul_s, 3),
            "mix_events": self.mix_events,
            "contaminated": self.contaminated,
            "contaminants": sorted(self.contaminants),
        }
        if self.mobile_analytes_ul or self.bound_analytes_ul or self.immobilized_beads_ul or self.wash_cycles:
            base["solid_phase"] = {
                "mobile_analytes_ul": {k: round(v, 4) for k, v in self.mobile_analytes_ul.items() if v > 1e-9},
                "bound_analytes_ul": {k: round(v, 4) for k, v in self.bound_analytes_ul.items() if v > 1e-9},
                "immobilized_beads_ul": {k: round(v, 4) for k, v in self.immobilized_beads_ul.items() if v > 1e-9},
                "wash_cycles": self.wash_cycles,
            }
        if self.addition_events:
            base["addition_events"] = self.addition_events
        return base


@dataclass
class TipChannelState:
    mounted: bool = False
    tip_source: str = ""
    volume_ul: float = 0.0
    components_ul: Dict[str, float] = field(default_factory=dict)
    mobile_analytes_ul: Dict[str, float] = field(default_factory=dict)
    touched_reagents: set = field(default_factory=set)
    touched_wells: List[str] = field(default_factory=list)
    air_gap_ul: float = 0.0

    def clear_tip(self) -> None:
        self.mounted = False
        self.tip_source = ""
        self.volume_ul = 0.0
        self.air_gap_ul = 0.0
        self.components_ul.clear()
        self.mobile_analytes_ul.clear()
        self.touched_reagents.clear()
        self.touched_wells.clear()


@dataclass
class ContaminationEvent:
    command_index: int
    command_type: str
    pipette_id: str
    well_key: str
    foreign_reagents: List[str]
    reason: str

    def to_dict(self) -> Dict[str, Any]:
        return {
            "command_index": self.command_index,
            "command_type": self.command_type,
            "pipette_id": self.pipette_id,
            "well_key": self.well_key,
            "foreign_reagents": self.foreign_reagents,
            "reason": self.reason,
        }


@dataclass
class PhysicalViolation:
    command_index: int
    code: str
    well_key: str
    detail: str

    def to_dict(self) -> Dict[str, Any]:
        return {
            "command_index": self.command_index,
            "code": self.code,
            "well_key": self.well_key,
            "detail": self.detail,
        }


# A dispense whose wellLocation origin is the well top and whose z offset is no lower than
# this many millimetres below the rim is treated as non-contact ("touchless") dispensing:
# the tip never enters the liquid, so it neither picks up the well's reagents nor deposits
# tip-exterior carryover. Wells filled beyond NON_CONTACT_MAX_FILL_FRACTION of their capacity
# are excluded because the meniscus may reach the tip.
NON_CONTACT_MIN_TOP_OFFSET_MM = -3.0
NON_CONTACT_MAX_FILL_FRACTION = 0.80


def is_non_contact_dispense(well_location: Mapping[str, Any], total_volume_ul: float,
                            max_volume_ul: Optional[float]) -> bool:
    if (well_location or {}).get("origin") != "top":
        return False
    z = float(((well_location or {}).get("offset") or {}).get("z", 0.0))
    if z < NON_CONTACT_MIN_TOP_OFFSET_MM:
        return False
    if max_volume_ul is not None and max_volume_ul > 0 and total_volume_ul > NON_CONTACT_MAX_FILL_FRACTION * max_volume_ul:
        return False
    return True


class OpentronsStateTracker:
    """Replays Opentrons analysis.json commands into a Sim-and-Real chemical ledger."""

    NEUTRAL_ROLES = {"buffer", "media", "diluent", "water", "wash", "eluent", "waste"}
    WASH_ROLES = {"wash"}
    ELUENT_ROLES = {"eluent", "water"}

    def __init__(
        self,
        initial_setup: Optional[Mapping[str, Any]] = None,
        reagent_specs: Optional[Mapping[str, Mapping[str, Any]]] = None,
    ) -> None:
        self.initial_setup = dict(initial_setup or {})
        self.reagent_specs: Dict[str, ReagentSpec] = {}
        for name, cfg in (reagent_specs or {}).items():
            self.reagent_specs[name] = ReagentSpec(
                name=name,
                stock_conc=float(cfg.get("stock_conc", 1.0)),
                unit=str(cfg.get("unit", "X")),
                role=str(cfg.get("role", "reagent")),
            )

        self.module_meta: Dict[str, Dict[str, Any]] = {}
        self.labware_meta: Dict[str, Dict[str, Any]] = {}
        self.pipette_meta: Dict[str, Dict[str, Any]] = {}
        self.liquid_id_to_name: Dict[str, str] = {}
        self.waste_wells: set = set()

        self.wells: Dict[str, WellChemicalState] = {}
        self.pipette_tips: Dict[str, List[TipChannelState]] = {}

        self.contamination_events: List[ContaminationEvent] = []
        self.non_contact_dispenses: int = 0
        self.physical_violations: List[PhysicalViolation] = []
        self.thermal_events: List[Dict[str, Any]] = []
        self.magnetic_events: List[Dict[str, Any]] = []
        self.wait_events: List[Dict[str, Any]] = []
        self.reagent_max_flow_rates: Dict[str, float] = {}

        self.tips_used: int = 0
        self.total_commands: int = 0
        self.simulation_errors: List[Any] = []

    def _get_or_create_well(self, labware_id: str, well_name: str) -> WellChemicalState:
        key = f"{labware_id}:{well_name}"
        if key not in self.wells:
            meta = self.labware_meta.get(labware_id, {})
            self.wells[key] = WellChemicalState(
                labware_id=labware_id,
                well_name=well_name,
                slot=str(meta.get("slot", "")),
                load_name=str(meta.get("load_name", "")),
                max_volume_ul=meta.get("max_well_volume_ul"),
            )
        return self.wells[key]

    def _infer_channels(self, pipette_name: str) -> int:
        name = (pipette_name or "").lower()
        if "96" in name:
            return 96
        if "multi" in name or "8" in name:
            return 8
        return 1

    def _is_384_labware(self, labware_id: str) -> bool:
        load_name = str(self.labware_meta.get(labware_id, {}).get("load_name", "")).lower()
        return "384" in load_name

    def _is_reservoir(self, labware_id: str) -> bool:
        meta = self.labware_meta.get(labware_id, {})
        if meta.get("is_reservoir") is not None:
            return bool(meta["is_reservoir"])
        load_name = str(meta.get("load_name", "")).lower()
        return "reservoir" in load_name

    def _module_for_labware(self, labware_id: str) -> Optional[Dict[str, Any]]:
        mod_id = self.labware_meta.get(labware_id, {}).get("module_id")
        return self.module_meta.get(mod_id) if mod_id else None

    def _ensure_pipette_channels(self, pipette_id: str) -> List[TipChannelState]:
        if pipette_id not in self.pipette_tips:
            channels = int(self.pipette_meta.get(pipette_id, {}).get("channels", 1))
            self.pipette_tips[pipette_id] = [TipChannelState() for _ in range(channels)]
        return self.pipette_tips[pipette_id]

    def _record_reagent_flow(self, reagent: str, flow_rate: float) -> None:
        if flow_rate > 0 and reagent != "_bead_supernatant":
            prev = self.reagent_max_flow_rates.get(reagent, 0.0)
            if flow_rate > prev:
                self.reagent_max_flow_rates[reagent] = round(flow_rate, 4)

    def _seed_well_reagent(
        self,
        labware_id: str,
        well_name: str,
        reagent_name: str,
        volume_ul: float,
        dead_volume_ul: float = 0.0,
    ) -> None:
        w = self._get_or_create_well(labware_id, well_name)
        spec = self.reagent_specs.get(reagent_name, ReagentSpec(name=reagent_name))
        if spec.role == "waste":
            self.waste_wells.add(w.key)
            if dead_volume_ul > 0:
                w.dead_volume_ul = max(w.dead_volume_ul, dead_volume_ul)
            return
        w.total_volume_ul += volume_ul
        w.components_ul[reagent_name] = w.components_ul.get(reagent_name, 0.0) + volume_ul
        if dead_volume_ul > 0:
            w.dead_volume_ul = max(w.dead_volume_ul, dead_volume_ul)
        if reagent_name not in self.reagent_specs:
            self.reagent_specs[reagent_name] = spec

    def _apply_initial_setup_by_slot(self) -> None:
        slot_to_lw: Dict[str, str] = {}
        for lw_id, meta in self.labware_meta.items():
            if meta.get("slot"):
                slot_to_lw[str(meta["slot"])] = lw_id

        for key, spec in self.initial_setup.items():
            if ":" not in key:
                continue
            prefix, well_name = key.split(":", 1)
            lw_id = prefix if prefix in self.labware_meta else slot_to_lw.get(prefix, prefix)
            vol = float(spec.get("volume_ul", 0.0))
            reagent = str(spec.get("reagent", spec.get("liquid_name", "unknown_reagent")))
            dead = float(spec.get("dead_volume_ul", 0.0))
            role = str(spec.get("role", "reagent"))
            if "stock_conc" in spec or "role" in spec:
                self.reagent_specs[reagent] = ReagentSpec(
                    name=reagent,
                    stock_conc=float(spec.get("stock_conc", 1.0)),
                    unit=str(spec.get("unit", "X")),
                    role=role,
                )
            self._seed_well_reagent(lw_id, well_name, reagent, vol, dead_volume_ul=dead)

    def _is_wash_reagent(self, name: str) -> bool:
        role = self.reagent_specs.get(name, ReagentSpec(name=name)).role
        low = name.lower()
        return role in self.WASH_ROLES or "ethanol" in low or "wash" in low

    def _is_eluent_reagent(self, name: str) -> bool:
        role = self.reagent_specs.get(name, ReagentSpec(name=name)).role
        low = name.lower()
        return role == "eluent" or "elut" in low or (role == "water" and "elut" in low)

    def _engage_magnet(self, mod_id: str) -> None:
        for lw_id, meta in self.labware_meta.items():
            if meta.get("module_id") != mod_id:
                continue
            for well in self.wells.values():
                if well.labware_id != lw_id:
                    continue
                bead_names = [
                    k for k, v in well.components_ul.items()
                    if v > 1e-9 and self.reagent_specs.get(k, ReagentSpec(name=k)).role == "beads"
                ]
                has_beads = bool(bead_names) or any(v > 1e-9 for v in well.immobilized_beads_ul.values())
                if not has_beads:
                    continue
                # Immobilize suspended beads onto the magnet wall; carrier fluid stays in _bead_supernatant.
                for bname in bead_names:
                    bvol = well.components_ul.pop(bname, 0.0)
                    well.immobilized_beads_ul[bname] = well.immobilized_beads_ul.get(bname, 0.0) + bvol
                    well.components_ul["_bead_supernatant"] = well.components_ul.get("_bead_supernatant", 0.0) + bvol
                # Determine whether well is in binding mode vs elution mode.
                eluent_vol = sum(
                    v for k, v in well.components_ul.items()
                    if v > 1e-9 and (self._is_eluent_reagent(k) or self.reagent_specs.get(k, ReagentSpec(name=k)).role == "water")
                )
                binding_carrier = sum(
                    v for k, v in well.components_ul.items()
                    if v > 1e-9 and k == "_bead_supernatant"
                )
                in_elution = eluent_vol > 1e-9 and binding_carrier <= 0.15 * max(well.total_volume_ul, 1.0)
                if not in_elution:
                    for sname in list(well.components_ul):
                        if self.reagent_specs.get(sname, ReagentSpec(name=sname)).role == "sample":
                            svol = well.components_ul.pop(sname, 0.0)
                            if svol > 1e-9:
                                well.bound_analytes_ul[sname] = well.bound_analytes_ul.get(sname, 0.0) + svol
                                well.components_ul["_bead_supernatant"] = well.components_ul.get("_bead_supernatant", 0.0) + svol

    def _disengage_magnet(self, mod_id: str) -> None:
        for lw_id, meta in self.labware_meta.items():
            if meta.get("module_id") != mod_id:
                continue
            for well in self.wells.values():
                if well.labware_id != lw_id:
                    continue
                for bname, bvol in list(well.immobilized_beads_ul.items()):
                    if bvol <= 1e-9:
                        continue
                    carrier = min(bvol, well.components_ul.get("_bead_supernatant", 0.0))
                    if carrier > 1e-9:
                        well.components_ul["_bead_supernatant"] -= carrier
                        well.components_ul[bname] = well.components_ul.get(bname, 0.0) + carrier
                        well.immobilized_beads_ul[bname] = max(0.0, bvol - carrier)
                self._maybe_release_bound_analytes(well)

    def _maybe_release_bound_analytes(self, well: WellChemicalState) -> None:
        mod = self._module_for_labware(well.labware_id)
        if mod and mod.get("engaged"):
            return
        if not any(v > 1e-9 for v in well.bound_analytes_ul.values()):
            return
        eluent_vol = sum(
            v for k, v in well.components_ul.items()
            if v > 1e-9 and (self._is_eluent_reagent(k) or self.reagent_specs.get(k, ReagentSpec(name=k)).role == "water")
        )
        wash_or_bind_vol = sum(
            v for k, v in well.components_ul.items()
            if v > 1e-9 and (self._is_wash_reagent(k) or k == "_bead_supernatant")
        )
        if eluent_vol > 1e-9 and wash_or_bind_vol <= 0.15 * max(well.total_volume_ul, 1.0):
            for sname, svol in list(well.bound_analytes_ul.items()):
                if svol > 1e-9:
                    well.mobile_analytes_ul[sname] = well.mobile_analytes_ul.get(sname, 0.0) + svol
            well.bound_analytes_ul.clear()

    def track_analysis(self, analysis: Mapping[str, Any]) -> Dict[str, Any]:
        self.simulation_errors = list(analysis.get("errors", []))

        for liq in analysis.get("liquids", []) or []:
            lid = str(liq.get("id", ""))
            lname = str(liq.get("displayName") or liq.get("name") or lid)
            if lid:
                self.liquid_id_to_name[lid] = lname

        for mod in analysis.get("modules", []) or []:
            mid = str(mod.get("id", ""))
            loc = mod.get("location") or {}
            slot = str(loc.get("slotName") or ("7" if "thermocycler" in str(mod.get("model", "")).lower() else ""))
            if mid:
                self.module_meta[mid] = {
                    "model": str(mod.get("model", "")),
                    "slot": slot,
                    "engaged": False,
                    "temperature_c": None,
                    "lid_closed": False,
                }

        for lw in analysis.get("labware", []) or []:
            lw_id = str(lw.get("id", ""))
            loc = lw.get("location") or {}
            mod_id = str(loc.get("moduleId") or "")
            slot = str(loc.get("slotName") or (self.module_meta.get(mod_id, {}).get("slot")) or "")
            load_name = str(lw.get("loadName") or "")
            if lw_id:
                self.labware_meta[lw_id] = {
                    "slot": slot,
                    "module_id": mod_id or None,
                    "load_name": load_name,
                    "display_name": lw.get("displayName", ""),
                }

        for pip in analysis.get("pipettes", []) or []:
            pid = str(pip.get("id", ""))
            pname = str(pip.get("pipetteName") or "")
            if pid:
                self.pipette_meta[pid] = {
                    "pipette_name": pname,
                    "mount": pip.get("mount", ""),
                    "channels": self._infer_channels(pname),
                }

        commands = analysis.get("commands", []) or []
        self.total_commands = len(commands)

        for cmd in commands:
            ctype = cmd.get("commandType", "")
            params = cmd.get("params") or {}
            result = cmd.get("result") or {}
            if ctype == "loadModule":
                mid = str(result.get("moduleId") or params.get("moduleId") or "")
                model = str(params.get("model") or "")
                loc = params.get("location") or {}
                slot = str(loc.get("slotName") or ("7" if "thermocycler" in model.lower() else ""))
                if mid:
                    self.module_meta[mid] = {
                        "model": model,
                        "slot": slot,
                        "engaged": False,
                        "temperature_c": None,
                        "lid_closed": False,
                    }
            elif ctype == "loadLabware":
                lw_id = str(result.get("labwareId") or params.get("labwareId") or "")
                loc = params.get("location") or {}
                mod_id = str(loc.get("moduleId") or "")
                slot = str(loc.get("slotName") or (self.module_meta.get(mod_id, {}).get("slot")) or "")
                load_name = str(params.get("loadName") or "")
                defn = result.get("definition") or {}
                max_vol = None
                wells_def = defn.get("wells") or {}
                ordering = defn.get("ordering") or []
                is_res = ("reservoir" in load_name.lower()) or (bool(ordering) and all(len(col) == 1 for col in ordering))
                if wells_def:
                    first_well = next(iter(wells_def.values()))
                    if "totalLiquidVolume" in first_well:
                        max_vol = float(first_well["totalLiquidVolume"])
                if lw_id:
                    self.labware_meta[lw_id] = {
                        "slot": slot,
                        "module_id": mod_id or None,
                        "load_name": load_name,
                        "max_well_volume_ul": max_vol,
                        "is_reservoir": is_res,
                    }
            elif ctype == "loadPipette":
                pid = str(result.get("pipetteId") or params.get("pipetteId") or "")
                pname = str(params.get("pipetteName") or "")
                if pid:
                    self.pipette_meta[pid] = {
                        "pipette_name": pname,
                        "mount": params.get("mount", ""),
                        "channels": self._infer_channels(pname),
                    }

        self._apply_initial_setup_by_slot()

        for idx, cmd in enumerate(commands):
            status = cmd.get("status", "succeeded")
            if status != "succeeded":
                continue
            ctype = str(cmd.get("commandType", ""))
            params = cmd.get("params") or {}

            if ctype == "loadLiquid":
                self._handle_load_liquid(params)
            elif ctype == "pickUpTip":
                self._handle_pickup_tip(params)
            elif ctype in ("dropTip", "dropTipInPlace"):
                self._handle_drop_tip(params)
            elif ctype == "aspirate":
                self._handle_aspirate(idx, params)
            elif ctype == "dispense":
                self._handle_dispense(idx, params)
            elif ctype in ("dispenseInPlace", "blowout", "blowOutInPlace"):
                self._handle_empty_in_place(params)
            elif ctype.startswith(("temperatureModule/", "thermocycler/")):
                self._handle_thermal(idx, ctype, params)
            elif ctype.startswith("magneticModule/"):
                self._handle_magnetic(idx, ctype, params)
            elif ctype in ("waitForDuration", "delay"):
                self.wait_events.append({"command_index": idx, "command_type": ctype, "params": params})

        return self.export_report()

    def _handle_thermal(self, idx: int, ctype: str, params: Mapping[str, Any]) -> None:
        mid = str(params.get("moduleId", ""))
        mod = self.module_meta.get(mid)
        if mod is not None:
            if ctype in ("temperatureModule/setTargetTemperature", "thermocycler/setTargetBlockTemperature"):
                mod["temperature_c"] = float(params.get("celsius", 0.0))
            elif ctype in ("temperatureModule/deactivate", "thermocycler/deactivateBlock"):
                mod["temperature_c"] = None
            elif ctype == "thermocycler/closeLid":
                mod["lid_closed"] = True
            elif ctype == "thermocycler/openLid":
                mod["lid_closed"] = False
            elif ctype == "thermocycler/runProfile":
                profile = params.get("profile") or []
                if profile and "celsius" in profile[-1]:
                    mod["temperature_c"] = float(profile[-1]["celsius"])
        self.thermal_events.append({"command_index": idx, "command_type": ctype, "params": params})

    def _handle_magnetic(self, idx: int, ctype: str, params: Mapping[str, Any]) -> None:
        mid = str(params.get("moduleId", ""))
        mod = self.module_meta.get(mid)
        if mod is not None:
            if ctype == "magneticModule/engage":
                mod["engaged"] = True
                self._engage_magnet(mid)
            elif ctype == "magneticModule/disengage":
                mod["engaged"] = False
                self._disengage_magnet(mid)
        self.magnetic_events.append({"command_index": idx, "command_type": ctype, "params": params})

    def _handle_load_liquid(self, params: Mapping[str, Any]) -> None:
        lw_id = str(params.get("labwareId", ""))
        liq_id = str(params.get("liquidId", ""))
        reagent_name = self.liquid_id_to_name.get(liq_id, liq_id or "unnamed_liquid")
        vol_by_well = params.get("volumeByWell") or {}
        for well_name, vol in vol_by_well.items():
            key = f"{lw_id}:{well_name}"
            if key in self.wells and self.wells[key].total_volume_ul > 0 and self.initial_setup:
                continue
            self._seed_well_reagent(lw_id, str(well_name), reagent_name, float(vol))

    def _handle_pickup_tip(self, params: Mapping[str, Any]) -> None:
        pid = str(params.get("pipetteId", ""))
        lw_id = str(params.get("labwareId", ""))
        well_name = str(params.get("wellName", ""))
        tips = self._ensure_pipette_channels(pid)
        for ch_idx, tip in enumerate(tips):
            tip.clear_tip()
            tip.mounted = True
            tip.tip_source = f"{lw_id}:{well_name}[ch{ch_idx}]"
        self.tips_used += len(tips)

    def _handle_drop_tip(self, params: Mapping[str, Any]) -> None:
        pid = str(params.get("pipetteId", ""))
        for tip in self._ensure_pipette_channels(pid):
            tip.clear_tip()

    def _handle_empty_in_place(self, params: Mapping[str, Any]) -> None:
        pid = str(params.get("pipetteId", ""))
        for tip in self._ensure_pipette_channels(pid):
            tip.volume_ul = 0.0
            tip.components_ul.clear()
            tip.mobile_analytes_ul.clear()

    def _check_cross_contamination(
        self,
        cmd_idx: int,
        cmd_type: str,
        pid: str,
        tip: TipChannelState,
        well: WellChemicalState,
    ) -> None:
        if well.key in self.waste_wells or not tip.touched_reagents:
            return
        if tip.touched_wells and tip.touched_wells[-1] == well.key:
            return

        well_reagents = (
            {k for k, v in well.components_ul.items() if v > 1e-9 and k != "_bead_supernatant"}
            | {k for k, v in well.mobile_analytes_ul.items() if v > 1e-9}
            | {k for k, v in well.bound_analytes_ul.items() if v > 1e-9}
            | {k for k, v in well.immobilized_beads_ul.items() if v > 1e-9}
        )
        foreign: List[str] = []
        for r in tip.touched_reagents:
            if r == "_bead_supernatant":
                continue
            role = self.reagent_specs.get(r, ReagentSpec(name=r)).role
            if cmd_type == "aspirate":
                if r not in well_reagents and role not in self.NEUTRAL_ROLES:
                    foreign.append(r)
                elif r not in well_reagents and well_reagents:
                    foreign.append(r)
            elif cmd_type == "dispense":
                in_current_load = tip.components_ul.get(r, 0.0) > 1e-9 or tip.mobile_analytes_ul.get(r, 0.0) > 1e-9
                if not in_current_load and r not in well_reagents and role not in self.NEUTRAL_ROLES:
                    foreign.append(r)

        if foreign:
            well.contaminated = True
            well.contaminants.update(foreign)
            self.contamination_events.append(
                ContaminationEvent(
                    command_index=cmd_idx,
                    command_type=cmd_type,
                    pipette_id=pid,
                    well_key=well.key,
                    foreign_reagents=sorted(set(foreign)),
                    reason=(
                        f"Tip previously touched {sorted(tip.touched_reagents)} "
                        f"before {cmd_type} at {well.key} (well had {sorted(well_reagents)})"
                    ),
                )
            )

    def _handle_aspirate(self, cmd_idx: int, params: Mapping[str, Any]) -> None:
        pid = str(params.get("pipetteId", ""))
        lw_id = str(params.get("labwareId", ""))
        well_name = str(params.get("wellName", ""))
        vol = float(params.get("volume", 0.0))
        flow_rate = float(params.get("flowRate", 0.0))
        wl = params.get("wellLocation") or {}
        is_air_gap = wl.get("origin") == "top" and float((wl.get("offset") or {}).get("z", 0.0)) > 1e-6

        mod = self._module_for_labware(lw_id)
        if mod and mod.get("lid_closed") and not is_air_gap:
            self.physical_violations.append(
                PhysicalViolation(cmd_idx, "LID_CLOSED_PIPETING", f"{lw_id}:{well_name}",
                                  "Attempted aspirate through closed thermocycler lid.")
            )

        tips = self._ensure_pipette_channels(pid)
        if is_air_gap:
            for tip in tips:
                tip.air_gap_ul += vol
            return
        target_wells = _expand_multichannel_wells(
            well_name, len(tips), is_384=self._is_384_labware(lw_id), is_reservoir=self._is_reservoir(lw_id)
        )

        for tip, w_name in zip(tips, target_wells):
            well = self._get_or_create_well(lw_id, w_name)
            if not tip.mounted:
                self.physical_violations.append(
                    PhysicalViolation(cmd_idx, "NO_TIP_MOUNTED", well.key,
                                      f"Pipette {pid} attempted aspirate without a tip.")
                )

            self._check_cross_contamination(cmd_idx, "aspirate", pid, tip, well)

            if flow_rate > 0:
                well.flow_rates_ul_s.append(flow_rate)
                well.max_flow_rate_ul_s = max(well.max_flow_rate_ul_s, flow_rate)

            available = well.total_volume_ul - well.dead_volume_ul
            if well.total_volume_ul > 0 and vol > available + 1e-6:
                self.physical_violations.append(
                    PhysicalViolation(
                        cmd_idx, "DRY_ASPIRATE", well.key,
                        f"Requested {vol:.2f} uL but usable volume is {available:.2f} uL "
                        f"(total={well.total_volume_ul:.2f}, dead={well.dead_volume_ul:.2f})",
                    )
                )

            if well.total_volume_ul > 1e-9:
                actual_vol = min(vol, well.total_volume_ul)
                ratio = actual_vol / well.total_volume_ul
                for comp, comp_vol in list(well.components_ul.items()):
                    taken = comp_vol * ratio
                    well.components_ul[comp] = max(0.0, comp_vol - taken)
                    tip.components_ul[comp] = tip.components_ul.get(comp, 0.0) + taken
                    if taken > 1e-9:
                        tip.touched_reagents.add(comp)
                        self._record_reagent_flow(comp, flow_rate)
                for aname, avol in list(well.mobile_analytes_ul.items()):
                    taken_a = avol * ratio
                    well.mobile_analytes_ul[aname] = max(0.0, avol - taken_a)
                    tip.mobile_analytes_ul[aname] = tip.mobile_analytes_ul.get(aname, 0.0) + taken_a
                    if taken_a > 1e-9:
                        tip.touched_reagents.add(aname)
                        self._record_reagent_flow(aname, flow_rate)
                well.total_volume_ul = max(0.0, well.total_volume_ul - actual_vol)
                tip.volume_ul += actual_vol
                if mod and mod.get("engaged") and well.pending_wash and well.total_volume_ul <= 5.0 + 1e-6:
                    well.wash_cycles += 1
                    well.pending_wash = False
            else:
                inferred_name = f"undeclared_{well.slot or lw_id}_{w_name}"
                tip.components_ul[inferred_name] = tip.components_ul.get(inferred_name, 0.0) + vol
                tip.touched_reagents.add(inferred_name)
                tip.volume_ul += vol

            tip.touched_wells.append(well.key)
            well.history.append(f"#{cmd_idx}:aspirate({vol}uL@{flow_rate}uL/s)")

    def _handle_dispense(self, cmd_idx: int, params: Mapping[str, Any]) -> None:
        pid = str(params.get("pipetteId", ""))
        lw_id = str(params.get("labwareId", ""))
        well_name = str(params.get("wellName", ""))
        vol = float(params.get("volume", 0.0))
        flow_rate = float(params.get("flowRate", 0.0))
        well_location = params.get("wellLocation") or {}

        mod = self._module_for_labware(lw_id)
        if mod and mod.get("lid_closed"):
            self.physical_violations.append(
                PhysicalViolation(cmd_idx, "LID_CLOSED_PIPETING", f"{lw_id}:{well_name}",
                                  "Attempted dispense through closed thermocycler lid.")
            )

        tips = self._ensure_pipette_channels(pid)
        target_wells = _expand_multichannel_wells(
            well_name, len(tips), is_384=self._is_384_labware(lw_id), is_reservoir=self._is_reservoir(lw_id)
        )

        for tip, w_name in zip(tips, target_wells):
            well = self._get_or_create_well(lw_id, w_name)
            if not tip.mounted:
                self.physical_violations.append(
                    PhysicalViolation(cmd_idx, "NO_TIP_MOUNTED", well.key,
                                      f"Pipette {pid} attempted dispense without a tip.")
                )

            is_mix = bool(tip.touched_wells and tip.touched_wells[-1] == well.key)
            if is_mix:
                well.mix_events += 1

            non_contact = is_non_contact_dispense(well_location, well.total_volume_ul, well.max_volume_ul)
            if non_contact:
                self.non_contact_dispenses += 1
            else:
                self._check_cross_contamination(cmd_idx, "dispense", pid, tip, well)

            if flow_rate > 0:
                well.flow_rates_ul_s.append(flow_rate)
                well.max_flow_rate_ul_s = max(well.max_flow_rate_ul_s, flow_rate)

            added_reagents: List[str] = []
            eff_vol = vol
            if tip.air_gap_ul > 1e-9:
                used_air = min(eff_vol, tip.air_gap_ul)
                tip.air_gap_ul = max(0.0, tip.air_gap_ul - used_air)
                eff_vol = max(0.0, eff_vol - used_air)
            if tip.volume_ul > 1e-9:
                actual_vol = min(eff_vol, tip.volume_ul)
                ratio = actual_vol / tip.volume_ul
                for comp, comp_vol in list(tip.components_ul.items()):
                    given = comp_vol * ratio
                    tip.components_ul[comp] = max(0.0, comp_vol - given)
                    if well.key not in self.waste_wells:
                        well.components_ul[comp] = well.components_ul.get(comp, 0.0) + given
                    if given > 1e-9:
                        added_reagents.append(comp)
                        self._record_reagent_flow(comp, flow_rate)
                for aname, avol in list(tip.mobile_analytes_ul.items()):
                    given_a = avol * ratio
                    tip.mobile_analytes_ul[aname] = max(0.0, avol - given_a)
                    if well.key not in self.waste_wells:
                        well.mobile_analytes_ul[aname] = well.mobile_analytes_ul.get(aname, 0.0) + given_a
                    if given_a > 1e-9:
                        added_reagents.append(aname)
                        self._record_reagent_flow(aname, flow_rate)
                tip.volume_ul = max(0.0, tip.volume_ul - actual_vol)
                if well.key not in self.waste_wells:
                    well.total_volume_ul += actual_vol
            elif well.key not in self.waste_wells:
                well.total_volume_ul += eff_vol

            if well.key not in self.waste_wells:
                if not is_mix and added_reagents:
                    well.addition_events.append({
                        "command_index": cmd_idx,
                        "reagents": sorted({r for r in added_reagents if r != "_bead_supernatant"}),
                        "module_temp_c": mod.get("temperature_c") if mod else None,
                    })
                if mod and mod.get("engaged") and any(self._is_wash_reagent(r) for r in added_reagents):
                    well.pending_wash = True
                self._maybe_release_bound_analytes(well)
                if not non_contact:
                    for comp, comp_vol in well.components_ul.items():
                        if comp_vol > 1e-9 and comp != "_bead_supernatant":
                            tip.touched_reagents.add(comp)
                    for aname, avol in well.mobile_analytes_ul.items():
                        if avol > 1e-9:
                            tip.touched_reagents.add(aname)
            if not non_contact:
                tip.touched_wells.append(well.key)

            if (well.key not in self.waste_wells and well.max_volume_ul is not None
                    and well.total_volume_ul > well.max_volume_ul + 1e-6):
                self.physical_violations.append(
                    PhysicalViolation(
                        cmd_idx, "WELL_OVERFLOW", well.key,
                        f"Volume {well.total_volume_ul:.2f} uL exceeds max capacity {well.max_volume_ul:.2f} uL",
                    )
                )
            well.history.append(f"#{cmd_idx}:dispense({vol}uL@{flow_rate}uL/s{',non-contact' if non_contact else ''})")

    def export_report(self) -> Dict[str, Any]:
        non_empty_wells = {
            k: w.to_dict(self.reagent_specs)
            for k, w in sorted(self.wells.items())
            if (w.total_volume_ul > 1e-6 or w.contaminated or any(v > 1e-6 for v in w.bound_analytes_ul.values()))
            and k not in self.waste_wells
        }
        return {
            "summary": {
                "total_commands": self.total_commands,
                "simulation_error_count": len(self.simulation_errors),
                "tips_used": self.tips_used,
                "non_empty_wells": len(non_empty_wells),
                "cross_contamination_count": len(self.contamination_events),
                "non_contact_dispense_count": self.non_contact_dispenses,
                "physical_violation_count": len(self.physical_violations),
                "thermal_event_count": len(self.thermal_events),
                "magnetic_event_count": len(self.magnetic_events),
            },
            "wells": non_empty_wells,
            "contamination_events": [e.to_dict() for e in self.contamination_events],
            "physical_violations": [v.to_dict() for v in self.physical_violations],
            "thermal_events": self.thermal_events,
            "magnetic_events": self.magnetic_events,
            "wait_events": self.wait_events,
            "reagent_max_flow_rates": self.reagent_max_flow_rates,
        }


def main() -> None:
    parser = argparse.ArgumentParser(description="SciOT-Bench Bundled Sim-and-Real State Tracker")
    parser.add_argument("--analysis", type=Path, required=True, help="Path to Opentrons analysis.json")
    parser.add_argument("--tasks", type=Path, help="Optional path to sciot_bench_tasks.json")
    parser.add_argument("--task-id", type=str, help="Task ID inside sciot_bench_tasks.json")
    args = parser.parse_args()
    analysis = json.loads(args.analysis.read_text(encoding="utf-8"))
    initial_setup: Dict[str, Any] = {}
    if args.tasks and args.task_id:
        bank = json.loads(args.tasks.read_text(encoding="utf-8"))
        for t in bank.get("tasks", []):
            if t.get("task_id") == args.task_id:
                initial_setup = t.get("initial_setup_map", {})
                break
    report = OpentronsStateTracker(initial_setup=initial_setup).track_analysis(analysis)
    print(json.dumps(report, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()

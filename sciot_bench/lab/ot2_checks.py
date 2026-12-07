"""Static OT-2 command-stream gate checks and pipette nominal-range diagnostics."""

from __future__ import annotations

import math
from typing import Any, Dict, List, Mapping, Sequence, Set

SUPPORTED_OT2_COMMANDS = {
    "home", "loadModule", "loadLabware", "loadPipette", "loadLiquid", "comment",
    "waitForDuration", "waitForResume", "pause", "delay", "moveToWell", "moveToAddressableArea",
    "moveToAddressableAreaForDropTip", "moveRelative", "moveToCoordinates",
    "touchTip", "airGap", "airGapInPlace", "aspirateInPlace",
    "prepareToAspirate", "configureForVolume",
    "pickUpTip", "dropTip", "dropTipInPlace", "aspirate", "dispense",
    "dispenseInPlace", "blowout", "blowOutInPlace",
    "temperatureModule/setTargetTemperature", "temperatureModule/waitForTemperature",
    "temperatureModule/deactivate",
    "thermocycler/openLid", "thermocycler/closeLid",
    "thermocycler/setTargetLidTemperature", "thermocycler/setTargetBlockTemperature",
    "thermocycler/waitForBlockTemperature", "thermocycler/waitForLidTemperature",
    "thermocycler/runProfile", "thermocycler/runExtendedProfile",
    "thermocycler/deactivateLid", "thermocycler/deactivateBlock",
    "magneticModule/engage", "magneticModule/disengage",
}


def check_ot2_analysis(
    analysis: Mapping[str, Any],
    allowed_pipettes: Sequence[str],
    waste_slots_wells: Set[str] = frozenset(),
    allow_read_only: bool = False,
) -> str | None:
    if not isinstance(analysis, dict) or analysis.get("result") != "ok" or analysis.get("errors") != []:
        return "simulation_failed"
    commands = analysis.get("commands")
    if not isinstance(commands, list) or any(not isinstance(cmd, dict) for cmd in commands):
        return "malformed_analysis"
    has_dispense = any(cmd.get("commandType") == "dispense" for cmd in commands)
    if not commands or (not has_dispense and not allow_read_only):
        return "empty_or_no_transfer"
    if any(cmd.get("status") != "succeeded" for cmd in commands):
        return "unsuccessful_commands"
    if analysis.get("robotType") != "OT-2 Standard":
        return "wrong_robot_type"
    if any(cmd.get("commandType") not in SUPPORTED_OT2_COMMANDS for cmd in commands):
        return "unsupported_replay_command"

    pipettes = {p["id"]: p["pipetteName"] for p in analysis.get("pipettes", []) if isinstance(p, dict) and "id" in p}
    for cmd in commands:
        if cmd.get("commandType") == "loadPipette":
            res = cmd.get("result") or {}
            prm = cmd.get("params") or {}
            pid = res.get("pipetteId") or prm.get("pipetteId")
            if pid and prm.get("pipetteName"):
                pipettes.setdefault(pid, prm["pipetteName"])
    active = {cmd.get("params", {}).get("pipetteId") for cmd in commands if cmd.get("commandType") in {"aspirate", "dispense"}}
    if (active or not allow_read_only) and (not active or any(pipettes.get(pid) not in set(allowed_pipettes) for pid in active)):
        return "unsupported_pipette"

    mod_slots = {}
    lw_slots = {}
    for mod in analysis.get("modules", []) or []:
        if isinstance(mod, dict) and "id" in mod:
            mod_slots[mod["id"]] = str((mod.get("location") or {}).get("slotName") or "")
    for lw in analysis.get("labware", []) or []:
        if isinstance(lw, dict) and "id" in lw:
            loc = lw.get("location") or {}
            lw_slots[lw["id"]] = str(loc.get("slotName") or mod_slots.get(loc.get("moduleId"), "") or "")
    for cmd in commands:
        ctype = cmd.get("commandType")
        prm = cmd.get("params") or {}
        res = cmd.get("result") or {}
        if ctype == "loadModule":
            mid = res.get("moduleId") or prm.get("moduleId")
            if mid:
                mod_slots[mid] = str(
                    (prm.get("location") or {}).get("slotName")
                    or ("7" if "thermocycler" in str(prm.get("model", "")).lower() else "")
                )
        elif ctype == "loadLabware":
            lid = res.get("labwareId") or prm.get("labwareId")
            loc = prm.get("location") or {}
            if lid:
                lw_slots[lid] = str(loc.get("slotName") or mod_slots.get(loc.get("moduleId"), "") or "")

    mounted: Dict[str, bool] = {}
    residual: Dict[str, float] = {}
    last_target: Dict[str, str] = {}
    for cmd in commands:
        kind = cmd["commandType"]
        params = cmd.get("params", {})
        pid = params.get("pipetteId")
        if kind == "pickUpTip":
            if mounted.get(pid):
                return "double_tip_pickup"
            mounted[pid] = True
            residual[pid] = 0.0
        elif kind in {"dropTip", "dropTipInPlace"}:
            if not mounted.get(pid):
                return "drop_without_tip"
            mounted[pid] = False
            residual[pid] = 0.0
        elif kind in {"aspirate", "dispense"}:
            if not mounted.get(pid):
                return "transfer_without_tip"
            vol = float(params.get("volume", 0.0))
            residual[pid] = residual.get(pid, 0.0) + (vol if kind == "aspirate" else -vol)
            slot = lw_slots.get(params.get("labwareId"), "")
            last_target[pid] = f"{slot}:{params.get('wellName', '')}"
        elif kind in {"dispenseInPlace"}:
            if not mounted.get(pid):
                return "transfer_without_tip"
            vol = float(params.get("volume", 0.0))
            residual[pid] = max(0.0, residual.get(pid, 0.0) - vol)
        elif kind in {"blowout", "blowOutInPlace"}:
            slot = lw_slots.get(params.get("labwareId"), "")
            well_ref = f"{slot}:{params.get('wellName', '')}" if params.get("wellName") else last_target.get(pid, "")
            if well_ref in waste_slots_wells:
                residual[pid] = 0.0
            elif not math.isclose(residual.get(pid, 0.0), 0.0, rel_tol=0, abs_tol=1e-6):
                return "unsupported_liquid_blowout"
    if any(mounted.values()):
        return "tip_still_mounted"
    return None


def transfer_diagnostics(analysis: Mapping[str, Any]) -> Dict[str, Any]:
    pipettes = {p["id"]: p["pipetteName"] for p in analysis.get("pipettes", []) if isinstance(p, dict) and "id" in p}
    for cmd in analysis.get("commands", []):
        if cmd.get("commandType") == "loadPipette":
            res = cmd.get("result") or {}
            prm = cmd.get("params") or {}
            pid = res.get("pipetteId") or prm.get("pipetteId")
            if pid and prm.get("pipetteName"):
                pipettes.setdefault(pid, prm["pipetteName"])
    volumes: List[float] = []
    sub_nominal = 0
    for cmd in analysis.get("commands", []):
        if cmd.get("commandType") in {"aspirate", "dispense"}:
            prm = cmd.get("params") or {}
            vol = float(prm.get("volume", 0.0))
            if vol <= 0:
                continue
            volumes.append(vol)
            pname = pipettes.get(prm.get("pipetteId"), "")
            nominal_min = 1.0 if "p20" in pname else 20.0
            if vol < nominal_min - 1e-7:
                sub_nominal += 1
    return {
        "min_transfer_volume_ul": round(min(volumes), 4) if volumes else None,
        "sub_nominal_volume_transfers": sub_nominal,
    }

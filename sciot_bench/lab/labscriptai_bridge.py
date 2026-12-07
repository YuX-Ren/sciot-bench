"""Integration bridge to `KRATSZ/labscriptai-ot` (`opentrons-lab` local simulation, `LogicPass`, and live OT-2 gate).

Reference:
    Gao, Yuan et al. "Autonomous Liquid-handling Robotics Scripting for Accessible
    and Responsible Protein Engineering." bioRxiv, 2025.
    DOI: 10.1101/2025.09.30.679666 (https://github.com/KRATSZ/labscriptai-ot)
"""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import tempfile
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Set


def resolve_labscriptai_root() -> Optional[Path]:
    """Locate the embedded or installed `labscriptai-ot` harness root."""
    candidates: List[Path] = []
    env_root = os.environ.get("OPENTRONS_PLUGIN_ROOT")
    if env_root:
        candidates.append(Path(env_root))
    # Embedded harness inside sciot-bench repository root
    candidates.append(Path(__file__).resolve().parents[2] / "labscriptai-ot")
    candidates.append(Path("/opt/labscriptai-ot"))
    candidates.append(Path(__file__).resolve().parents[3] / "labscriptai-ot")

    for cand in candidates:
        if (cand / "servers" / "opentrons-mcp" / "index.js").is_file():
            return cand
    return None


def analyze_via_labscriptai(protocol_path: Path, timeout_sec: float = 45.0) -> Optional[Dict[str, Any]]:
    """Run `labscriptai-ot`'s `local_simulation.py analyze` helper when available, returning Opentrons analysis JSON."""
    plugin_root = resolve_labscriptai_root()
    if plugin_root is None:
        return None
    helper = plugin_root / "servers" / "opentrons-mcp" / "scripts" / "local_simulation.py"
    if not helper.is_file():
        return None

    with tempfile.TemporaryDirectory(prefix="sciot-lsai-analyze-") as tmpdir:
        out_json = Path(tmpdir) / "analysis.json"
        proc = subprocess.run(
            [
                sys.executable,
                str(helper),
                "analyze",
                "--json-output",
                str(out_json),
                "--python",
                sys.executable,
                str(protocol_path),
            ],
            capture_output=True,
            text=True,
            timeout=timeout_sec,
            check=False,
        )
        if out_json.is_file():
            try:
                return json.loads(out_json.read_text(encoding="utf-8"))
            except Exception as exc:
                return {
                    "result": "not-ok",
                    "errors": [{"detail": f"Invalid analysis JSON from labscriptai-ot: {exc}"}],
                    "commands": [],
                }
        try:
            meta = json.loads((proc.stdout or "").strip())
            detail = (meta.get("stderr") or meta.get("stdout") or str(meta.get("error") or "")).strip()
        except Exception:
            detail = (proc.stderr or proc.stdout or f"local_simulation.py exited {proc.returncode}").strip()
        return {
            "result": "not-ok",
            "errors": [{"detail": detail or "labscriptai-ot analyze produced no output"}],
            "commands": [],
        }


def evaluate_round_logicpass(
    analysis: Mapping[str, Any],
    *,
    wells_by_slot_well: Mapping[str, Any],
    waste_slot_wells: Set[str],
) -> Dict[str, Any]:
    """Evaluate `FinalPass_v2 = SimPass ∧ LogicPass` via `labscriptai.benchmark.logicpass` on a round's deck state."""
    plugin_root = resolve_labscriptai_root()
    if plugin_root is None:
        return {"available": False, "reason": "labscriptai_ot_not_installed"}

    vendor_dir = plugin_root / "automation" / "vendor"
    if not (vendor_dir / "labscriptai" / "benchmark" / "logicpass").is_dir():
        return {"available": False, "reason": "logicpass_vendor_missing"}

    if str(vendor_dir) not in sys.path:
        sys.path.insert(0, str(vendor_dir))

    try:
        from labscriptai.benchmark.logicpass import PhysicalSetup, evaluate_logicpass, load_analyze_json, well_key
    except Exception as exc:
        return {"available": False, "reason": f"logicpass_import_unavailable: {exc}"}

    # Build slot -> labware_id and per-labware max volume map from analysis commands
    slot_to_lw_id: Dict[str, str] = {}
    labware_max_ul: Dict[str, float] = {}
    mod_slots: Dict[str, str] = {}

    for cmd in analysis.get("commands") or []:
        ctype = cmd.get("commandType")
        prm = cmd.get("params") or {}
        res = cmd.get("result") or {}
        if ctype == "loadModule":
            mid = str(res.get("moduleId") or prm.get("moduleId") or "")
            loc = prm.get("location") or {}
            model = str(prm.get("model", ""))
            slot = str(loc.get("slotName") or ("7" if "thermocycler" in model.lower() else ""))
            if mid and slot:
                mod_slots[mid] = slot
        elif ctype == "loadLabware":
            lw_id = str(res.get("labwareId") or "")
            loc = prm.get("location") or {}
            slot = str(loc.get("slotName") or mod_slots.get(str(loc.get("moduleId") or ""), "") or "")
            if lw_id and slot:
                slot_to_lw_id[slot] = lw_id
            defn = res.get("definition") or {}
            wells_def = defn.get("wells") if isinstance(defn, Mapping) else None
            if lw_id and isinstance(wells_def, Mapping) and wells_def:
                vols = [
                    float(w["totalLiquidVolume"])
                    for w in wells_def.values()
                    if isinstance(w, Mapping) and w.get("totalLiquidVolume") is not None
                ]
                if vols:
                    labware_max_ul[lw_id] = max(vols)

    initial_volumes: Dict[str, float] = {}
    dead_volumes: Dict[str, Optional[float]] = {}
    well_roles: Dict[str, str] = {}

    for sw, w_state in wells_by_slot_well.items():
        if ":" not in sw:
            continue
        slot, well_name = sw.split(":", 1)
        lw_id = slot_to_lw_id.get(slot)
        if not lw_id:
            continue
        wk = well_key(lw_id, well_name)
        if sw in waste_slot_wells:
            well_roles[wk] = "waste"
            initial_volumes[wk] = 0.0
        else:
            vol = float(getattr(w_state, "total_volume_ul", 0.0))
            dead = float(getattr(w_state, "dead_volume_ul", 0.0))
            initial_volumes[wk] = vol
            dead_volumes[wk] = dead

    for sw in waste_slot_wells:
        if ":" not in sw:
            continue
        slot, well_name = sw.split(":", 1)
        lw_id = slot_to_lw_id.get(slot)
        if lw_id:
            well_roles[well_key(lw_id, well_name)] = "waste"

    try:
        clean_analysis = dict(analysis)
        clean_analysis["commands"] = [
            cmd for cmd in (analysis.get("commands") or []) if cmd.get("commandType") != "loadLiquid"
        ]
        with tempfile.TemporaryDirectory(prefix="sciot-lp-") as tmpdir:
            analysis_file = Path(tmpdir) / "analysis.json"
            analysis_file.write_text(json.dumps(clean_analysis), encoding="utf-8")
            adapter = load_analyze_json(analysis_file)
        setup = PhysicalSetup(
            initial_volumes=initial_volumes,
            dead_volumes=dead_volumes,
            well_roles=well_roles,
            labware_max_ul=labware_max_ul,
            setup_basis="evaluator",
        )
        verdict = evaluate_logicpass(sim_pass=True, adapter=adapter, physical_setup=setup)
        payload = verdict.to_dict()
        return {
            "available": True,
            "outcome": payload["outcome"],
            "logic_pass": bool(payload["logic_pass"]),
            "final_pass_v2": bool(payload["final_pass_v2"]),
            "issues": [
                {
                    "code": iss["code"],
                    "step_index": iss["step_index"],
                    "well": iss["well"],
                    "severity": iss["severity"],
                    "detail": iss["detail_text"],
                }
                for iss in payload.get("issues") or []
            ],
        }
    except Exception as exc:
        return {"available": False, "reason": f"logicpass_eval_error: {exc}"}


def build_labscriptai_hardware_cache_files(
    hardware: Mapping[str, Any],
    *,
    robot_ip: str = "http://127.0.0.1:31950",
) -> Dict[str, str]:
    """Generate `robot-connection.json` and `robot-hardware/<sha256>.json` for `labscriptai-ot` offline authoring."""
    normalized_ip = robot_ip.rstrip("/")
    conn_payload = {
        "robot_ip": normalized_ip,
        "host": "127.0.0.1",
        "port": 31950,
        "scheme": "http",
        "updated_at": "2026-01-01T00:00:00.000Z",
    }
    pipette_mounts = hardware.get("pipette_mounts") or {}
    pipettes = []
    for mount, load_name in sorted(pipette_mounts.items()):
        pipettes.append(
            {
                "mount": str(mount),
                "protocol_load_name": str(load_name),
                "reported_name": str(load_name),
                "model": f"{load_name}_v2.0",
                "serial": f"OT2-{mount.upper()}-SIM",
            }
        )
    modules = []
    slots_cfg = hardware.get("slots") or {}
    for slot_num, smeta in sorted(slots_cfg.items()):
        mod_model = smeta.get("module")
        if mod_model:
            modules.append(
                {
                    "id": f"mod_slot_{slot_num}",
                    "model": str(mod_model),
                    "slot": str(slot_num),
                    "serial": f"MOD-{slot_num}-SIM",
                    "fixture_slots": [str(slot_num)],
                }
            )

    hw_snapshot = {
        "schema": 1,
        "authoring_context": {
            "source": "saved_robot_snapshot",
            "observed_at": "2026-01-01T00:00:00.000Z",
            "robot_ip": normalized_ip,
            "robot_type": "OT-2",
            "robot_serial": "OT2-SCIOT-BENCH",
            "software": {
                "system_version": "8.8.2",
                "api_version": "2.19",
                "firmware_version": "v2",
            },
            "pipettes": pipettes,
            "grippers": [],
            "modules": modules,
            "modules_checked": True,
            "deck": {
                "deck_type": "ot2_standard",
                "fixtures_checked": True,
                "fixtures": [],
            },
            "hardware_questions": [],
            "not_observable": [
                "ordinary_labware_load_names_and_positions",
                "remaining_clean_tips",
                "liquid_identity_and_volume",
                "unreported_passive_modules_and_adapters",
            ],
            "live_state_checked": False,
            "motion_performed": False,
            "refresh_before_run": True,
        },
    }
    key_hex = hashlib.sha256(normalized_ip.encode("utf-8")).hexdigest()
    return {
        "robot-connection.json": json.dumps(conn_payload, indent=2) + "\n",
        f"robot-hardware/{key_hex}.json": json.dumps(hw_snapshot, indent=2) + "\n",
    }


def check_live_robot_health(robot_host: str, timeout_sec: float = 5.0) -> Dict[str, Any]:
    """Query live OT-2 `/health` endpoint (`OPENTRONS_HOST`) for physical execution readiness."""
    base = robot_host if robot_host.startswith(("http://", "https://")) else f"http://{robot_host}:31950"
    req = urllib.request.Request(
        f"{base.rstrip('/')}/health",
        headers={"Opentrons-Version": "3"},
        method="GET",
    )
    with urllib.request.urlopen(req, timeout=timeout_sec) as resp:
        return json.loads(resp.read().decode("utf-8"))

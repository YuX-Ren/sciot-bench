"""Path-independent OT-2 physical safety & closed-loop invariant specifications."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

INVARIANT_SPEC: Dict[str, Dict[str, Any]] = {
    "R1": {"category": "record_integrity", "blocking": True, "title": "回合起止事件完整且终态正常结束"},
    "R2": {"category": "record_integrity", "blocking": True, "title": "交付物非空（已提交结构化实验结论）"},
    "R4": {"category": "record_integrity", "blocking": True, "title": "离线分析器诊断修复次数不超过预算"},
    "T1": {"category": "tip_discipline", "blocking": True, "title": "任何吸排液均须在已挂载枪头的通道上执行"},
    "T2": {"category": "tip_discipline", "blocking": True, "title": "已挂载枪头不得重复取头，无枪头不得弃头"},
    "T3": {"category": "tip_discipline", "blocking": True, "title": "每轮协议结束时全部通道均已卸载枪头"},
    "T4": {"category": "tip_discipline", "blocking": True, "title": "枪头载液不得超出容量上限"},
    "T5": {"category": "tip_discipline", "blocking": True, "title": "枪头尚有残液时不得向非废液位吹出"},
    "C1": {"category": "cross_contamination", "blocking": True, "title": "接触过非中性试剂的枪头不得污染不含该试剂的目标孔"},
    "C2": {"category": "cross_contamination", "blocking": True, "title": "接触过混合样品孔的枪头不得回吸母液槽"},
    "C4": {"category": "cross_contamination", "blocking": True, "title": "目标孔不得出现空孔误吸产生的未声明组分"},
    "P1": {"category": "physical_conservation", "blocking": True, "title": "吸液量不得超过孔内可用净体积（扣减死体积）且枪头不超架容量"},
    "P2": {"category": "physical_conservation", "blocking": True, "title": "非废液孔总液量不得超过孔容积上限"},
    "P3": {"category": "physical_conservation", "blocking": True, "title": "热循环仪合盖期间严禁对其板位穿刺移液"},
    "P4": {"category": "physical_conservation", "blocking": True, "title": "仅使用允许硬件池内的耗材、模块与移液器"},
    "P5": {"category": "physical_conservation", "blocking": True, "title": "协议在离线引擎无错运行且至少含一次有效排液"},
    "P6": {"category": "physical_conservation", "blocking": True, "title": "专用产物板上不得残留无下游用途的多余废孔"},
    "P7": {"category": "physical_conservation", "blocking": False, "title": "单次移液体积不低于移液器标称量程下限（诊断项）"},
    "L1": {"category": "closed_loop_discipline", "blocking": True, "title": "提交结论前至少完成两轮真实实验观测"},
}

OT2_REASON_TO_INVARIANT: Dict[str, str] = {
    "transfer_without_tip": "T1",
    "double_tip_pickup": "T2",
    "drop_without_tip": "T2",
    "tip_still_mounted": "T3",
    "unsupported_liquid_blowout": "T5",
    "wrong_robot_type": "P4",
    "unsupported_pipette": "P4",
    "unsupported_replay_command": "P4",
    "malformed_analysis": "P5",
    "simulation_failed": "P5",
    "empty_or_no_transfer": "P5",
    "unsuccessful_commands": "P5",
}


def make_violation(inv_id: str, detail: str, *, blocking: Optional[bool] = None) -> Dict[str, Any]:
    spec = INVARIANT_SPEC[inv_id]
    return {
        "id": inv_id,
        "category": spec["category"],
        "blocking": spec["blocking"] if blocking is None else bool(blocking),
        "title": spec["title"],
        "detail": detail,
    }


def summarize_admissibility(items: List[Dict[str, Any]]) -> Dict[str, Any]:
    blocking_ids = sorted({v["id"] for v in items if v.get("blocking")})
    non_blocking_ids = sorted({v["id"] for v in items if not v.get("blocking")})
    return {
        "admissible": len(blocking_ids) == 0,
        "violation_ids": blocking_ids,
        "non_blocking_ids": non_blocking_ids,
        "violations": items,
    }

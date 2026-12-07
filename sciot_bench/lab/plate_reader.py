"""Noisy multimode microplate-reader forward models for the `lab-bench` sidecar.

Computes instrument signals strictly from the exact per-well chemical volumes (`components_ul`)
tracked by `OpentronsStateTracker`, incorporating realistic wet-lab CV (5.5%-6.0%), well-bottom
optical scatter, round-level lamp/temperature drift, Beer-Lambert saturation, reagent matrix
interference, cross-round reaction aging, and viscous fluid mixing stratification.
"""

from __future__ import annotations

import hashlib
import json
import math
from typing import Any, Dict, List, Mapping, Tuple


def _canonical(obj: Any) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def det_uniform(tag: list, low: float = 0.0, high: float = 1.0) -> float:
    digest = hashlib.sha256(_canonical(tag).encode("utf-8")).digest()
    frac = int.from_bytes(digest[:8], "big") / float(1 << 64)
    return low + (high - low) * frac


def det_normal(tag: list, std: float) -> float:
    if std <= 0.0:
        return 0.0
    u1 = max(1e-12, min(1.0 - 1e-12, det_uniform([*tag, "u1"], 0.0, 1.0)))
    u2 = det_uniform([*tag, "u2"], 0.0, 1.0)
    z = math.sqrt(-2.0 * math.log(u1)) * math.cos(2.0 * math.pi * u2)
    return z * std


def _well_sort_key(well_name: str) -> Tuple[str, int]:
    row = "".join(ch for ch in well_name if ch.isalpha()).upper()
    num = int("".join(ch for ch in well_name if ch.isdigit()) or "0")
    return row, num


def _conc_in_well(
    components_ul: Mapping[str, float],
    total_ul: float,
    reagent: str,
    reagents_cfg: Mapping[str, Mapping[str, Any]],
) -> float:
    if total_ul <= 1e-9:
        return 0.0
    vol = float(components_ul.get(reagent, 0.0))
    if vol <= 1e-9:
        return 0.0
    stock_conc = float((reagents_cfg.get(reagent) or {}).get("stock_conc", 0.0))
    return (vol / total_ul) * stock_conc


def micelle_nilered_truth(
    vp_200: float,
    vs_200: float,
    vn_200: float,
    ve_200: float,
    vprobe_200: float,
    params: Mapping[str, Any] | None = None,
) -> Dict[str, float]:
    """Physical model for mixed polymer-surfactant Nile Red encapsulation, solvatochromism & clouding."""
    prm = params or {}
    opt = prm.get("opt_volumes_ul") or {
        "Polymer_P": 52.0,
        "Surfactant_S": 36.0,
        "NaCl_Salt": 26.0,
        "Ethanol_Cosolvent": 0.0,
    }
    net_star = float(prm.get("net_rfu_star", 920.0))
    etoh_amp = float(prm.get("etoh_artifact_amp", 1480.0))
    probe_f = min(2.0, max(0.0, vprobe_200 / 20.0))

    cloud_excess = max(0.0, (vn_200 + 0.30 * vp_200) - 64.0)
    turbidity_600 = 0.038 + (
        0.85 * ((cloud_excess / 15.0) ** 2) / (1.0 + (cloud_excess / 15.0) ** 2) if vp_200 > 2.0 else 0.0
    )
    phase_stability = math.exp(-((cloud_excess / 11.0) ** 2))

    surf_bg = 165.0 * (max(0.0, vs_200 - 8.0) ** 2) / (484.0 + max(0.0, vs_200 - 8.0) ** 2)
    etoh_bg = etoh_amp * ((ve_200 / 52.0) ** 2) / (1.0 + (ve_200 / 52.0) ** 2)
    bg_rfu = (34.0 + surf_bg + etoh_bg) * probe_f

    if vp_200 <= 1e-6:
        net_encap = 0.0
    else:
        cmc_p = 1.0 - math.exp(-((vp_200 / 9.0) ** 2))
        dp = (vp_200 - float(opt["Polymer_P"])) / 21.0
        ds = (vs_200 - float(opt["Surfactant_S"])) / 18.0
        dn = (vn_200 - float(opt["NaCl_Salt"])) / 15.0
        etoh_disrupt = math.exp(-((ve_200 / 22.0) ** 2))
        net_encap = (
            net_star
            * cmc_p
            * math.exp(-0.5 * (dp * dp + ds * ds + dn * dn + 0.25 * dp * ds))
            * etoh_disrupt
            * phase_stability
            * probe_f
        )
    turbidity_scatter_rfu = 160.0 * max(0.0, turbidity_600 - 0.08)
    return {
        "net_encap_rfu": net_encap,
        "bg_rfu": bg_rfu,
        "total_clean_rfu": bg_rfu + net_encap + turbidity_scatter_rfu,
        "turbidity_600": turbidity_600,
    }


def simulate_plate_readout(
    *,
    task_id: str,
    seed: int,
    round_index: int,
    read_slot: str,
    slot_wells: Mapping[str, Mapping[str, Any]],
    reagents_cfg: Mapping[str, Mapping[str, Any]],
    reader_cfg: Mapping[str, Any],
    requested_channels: List[str] | None = None,
) -> Dict[str, Any]:
    """Compute realistic noisy multimode plate-reader signals for all non-empty wells on `read_slot`."""
    model = str(reader_cfg["model"])
    params = reader_cfg.get("params") or {}
    vol_min, vol_max = reader_cfg.get("read_volume_range_ul", [100.0, 300.0])
    ref_vol = float(reader_cfg.get("reference_volume_ul", 200.0))
    all_channels = [str(c) for c in (reader_cfg.get("channels") or [])]
    default_channels = [str(c) for c in (reader_cfg.get("default_channels") or all_channels)]
    active_channels = [str(c) for c in requested_channels] if requested_channels else default_channels

    readings: List[Dict[str, Any]] = []
    volume_warnings: List[str] = []

    for well_name in sorted(slot_wells.keys(), key=_well_sort_key):
        w = slot_wells[well_name]
        tot = float(w.get("total_volume_ul", 0.0))
        if tot <= 1e-6:
            continue
        comps = w.get("components_ul") or {}
        age_rounds = int(w.get("age_rounds", 0))
        mix_events = int(w.get("mix_events", 0))
        path_scale = max(0.25, min(1.8, tot / ref_vol))
        if tot < float(vol_min) - 1e-6 or tot > float(vol_max) + 1e-6:
            volume_warnings.append(
                f"{read_slot}:{well_name} volume {tot:.1f} uL outside recommended reader optical window [{vol_min:.0f}, {vol_max:.0f}] uL"
            )
        if age_rounds > 0:
            volume_warnings.append(
                f"{read_slot}:{well_name} was reacted/read {age_rounds} round(s) earlier; signal reflects substrate/dye aging"
            )

        tag_base = [task_id, seed, round_index, read_slot, well_name]
        round_tag = [task_id, seed, round_index, read_slot]
        row: Dict[str, Any] = {"well": well_name, "volume_ul": round(tot, 2)}

        if model == "reducing_protein_and_activity":
            # SCIOT-R01: Bidirectional matrix interference:
            # - BCA (562 nm): DTT reduces Cu2+ -> false-high signal; tolerates 0.25% SDS cleanly.
            # - Bradford (595 nm): tolerates 5 mM DTT cleanly; SDS (>0.012% in-well) quenches Coomassie-protein complex!
            # - pNPP catalytic hydrolysis initial rate (405 nm, AU/min).
            wt_r = str(params.get("wt_reagent", "Enzyme_WT"))
            mut_r = str(params.get("mut_reagent", "Enzyme_Mut"))
            protein_reagents = params.get("protein_reagents") or [wt_r, mut_r, "BSA_Standard"]
            dtt_stocks = params.get("dtt_5mm_stocks") or [wt_r, "Storage_Buffer_DTT"]
            sds_stocks = params.get("sds_025pct_stocks") or []

            c_prot = sum(_conc_in_well(comps, tot, r, reagents_cfg) for r in protein_reagents)
            c_dtt_mm = sum((float(comps.get(r, 0.0)) / tot) * 5.0 for r in dtt_stocks)
            c_sds_pct = sum((float(comps.get(r, 0.0)) / tot) * 0.25 for r in sds_stocks)

            bca_frac = float(comps.get("BCA_Working_Reagent", 0.0)) / tot
            bca_f = min(1.0, bca_frac / 0.60) if bca_frac > 1e-4 else 0.0
            bca_round_off = det_normal([*round_tag, "bca_off"], 0.010)
            a562_raw = (
                0.042
                + bca_round_off
                + (0.075 + 9.6 * c_prot + 4.4 * c_dtt_mm + 0.04 * c_sds_pct + 0.16 * age_rounds) * bca_f * path_scale
            )
            a562_sat = 2.45 * math.tanh(max(0.005, a562_raw) / 2.45)
            row["abs_562_nm"] = round(
                max(0.008, a562_sat + det_normal([*tag_base, "a562"], 0.010 + 0.055 * a562_sat)), 4
            )

            brad_frac = float(comps.get("Bradford_Coomassie_Reagent", 0.0)) / tot
            brad_f = min(1.0, brad_frac / 0.60) if brad_frac > 1e-4 else 0.0
            brad_round_off = det_normal([*round_tag, "brad_off"], 0.015)
            sds_quench = 1.0 / (1.0 + (c_sds_pct / 0.011) ** 2)
            brad_age = 0.76 ** age_rounds if age_rounds > 0 else 1.0
            net_595 = 1.55 * math.tanh(c_prot / 0.145) * sds_quench * brad_age * brad_f * path_scale
            net_595_noisy = net_595 * (1.0 + det_normal([*tag_base, "brad_cv"], 0.055))
            a595_raw = (
                0.038
                + (0.425 + brad_round_off + 0.0012 * c_dtt_mm - 0.55 * min(0.12, c_sds_pct) + 0.05 * age_rounds)
                * brad_f
                * path_scale
                + net_595_noisy
            )
            a595_sat = 2.30 * math.tanh(max(0.008, a595_raw) / 2.30)
            row["abs_595_nm"] = round(max(0.010, a595_sat + det_normal([*tag_base, "a595"], 0.009)), 4)

            c_pnpp = _conc_in_well(comps, tot, "pNPP_Substrate_10mM", reagents_cfg)
            mm_sub = c_pnpp / (0.35 + c_pnpp) if c_pnpp > 1e-6 else 0.0
            ug_wt = float(comps.get(wt_r, 0.0)) * float((reagents_cfg.get(wt_r) or {}).get("stock_conc", 0.0))
            ug_mut = float(comps.get(mut_r, 0.0)) * float((reagents_cfg.get(mut_r) or {}).get("stock_conc", 0.0))
            sa_wt = float(params.get("sa_wt_au_min_ug", 0.220))
            sa_mut = float(params.get("sa_mut_au_min_ug", 0.145))
            kin_age = 0.24 ** age_rounds if age_rounds > 0 else 1.0
            v_enz = (sa_wt * ug_wt + sa_mut * ug_mut) * mm_sub * (200.0 / tot) * kin_age
            v_enz_eff = 1.95 * math.tanh(v_enz / 1.95)
            v_bg = 0.0068 * c_pnpp * (0.55 ** age_rounds if age_rounds > 0 else 1.0)
            temp_gain = max(0.88, min(1.12, 1.0 + det_normal([*round_tag, "temp_gain"], 0.025)))
            rate_true = (v_enz_eff + v_bg) * path_scale * temp_gain
            rate_noisy = max(0.0, rate_true + det_normal([*tag_base, "r405"], 0.007 + 0.058 * rate_true))
            row["rate_405_au_min"] = round(rate_noisy, 4)

        elif model == "esterase_dmso_kinetics":
            # SCIOT-R02: Reversible inhibition with alkaline pNPA autohydrolysis AND DMSO cosolvent perturbation
            inh_r = str(params.get("inhibitor_reagent", "Inhibitor_Stock"))
            c_e = _conc_in_well(comps, tot, "Esterase_Stock", reagents_cfg)
            c_s = _conc_in_well(comps, tot, "Substrate_pNPA", reagents_cfg)
            c_i = _conc_in_well(comps, tot, inh_r, reagents_cfg)
            f_dmso = (float(comps.get(inh_r, 0.0)) + float(comps.get("DMSO_Solvent", 0.0))) / tot
            km = float(params.get("km_um", 220.0))
            ki = float(params.get("ki_um", 6.5))
            kcat = float(params.get("kcat_per_um", 64.0))
            k_bg = float(params.get("k_bg", 0.020))
            mech = str(params.get("mechanism", "uncompetitive"))

            dmso_activity = 1.0 / (1.0 + (f_dmso / 0.055) ** 2)
            km_eff = km * (1.0 + (max(0.0, f_dmso - 0.042) / 0.028) ** 2)
            precip = max(0.0, c_i - (180.0 + 2500.0 * f_dmso))
            c_i_soluble = c_i - 0.85 * precip

            kin_age = 0.20 ** age_rounds if age_rounds > 0 else 1.0
            v_bg = k_bg * c_s * (0.50 ** age_rounds if age_rounds > 0 else 1.0)
            if c_e <= 1e-9 or c_s <= 1e-9:
                v_cat = 0.0
            else:
                vmax = kcat * c_e * dmso_activity * kin_age
                if mech == "competitive":
                    v_cat = vmax * c_s / (km_eff * (1.0 + c_i_soluble / ki) + c_s)
                elif mech == "noncompetitive":
                    v_cat = vmax * c_s / ((km_eff + c_s) * (1.0 + c_i_soluble / ki))
                else:
                    v_cat = vmax * c_s / (km_eff + c_s * (1.0 + c_i_soluble / ki))

            rate_true = (v_cat + v_bg) * path_scale
            rate_noisy = max(0.0, rate_true + det_normal([*tag_base, "kin405"], 0.22 + 0.060 * rate_true))
            row["rate_405_au_min"] = round(rate_noisy, 4)
            a600 = (0.038 + (0.45 * (precip / 80.0) if precip > 0 else 0.0)) * path_scale
            row["abs_600_nm"] = round(max(0.008, a600 + det_normal([*tag_base, "a600"], 0.006)), 4)

        elif model == "trp_quenching_ife":
            # SCIOT-R03: BSA intrinsic Trp fluorescence screening across candidate ligands:
            # - Candidate_1: strong UV absorber causing pure inner-filter attenuation (0 true binding)
            # - Candidate_2: inert non-binder with weak UV absorbance (when binder_reagent == Candidate_3)
            # - binder_reagent (default Candidate_3, fallback Candidate_2): true 1:1 binder with tight Kd + mild UV absorbance
            binder_r = str(params.get("binder_reagent", "Candidate_3"))
            ife_decoy_r = str(params.get("ife_decoy_reagent", "Candidate_1"))
            inert_r = str(params.get("inert_reagent", "Candidate_2"))

            c_bsa = _conc_in_well(comps, tot, "Target_BSA", reagents_cfg)
            c_trp = _conc_in_well(comps, tot, "Free_L_Trp", reagents_cfg)
            c_decoy = _conc_in_well(comps, tot, ife_decoy_r, reagents_cfg)
            c_binder = _conc_in_well(comps, tot, binder_r, reagents_cfg)
            c_inert = _conc_in_well(comps, tot, inert_r, reagents_cfg) if inert_r != binder_r else 0.0

            kd_true = float(params.get("kd_binder_um", params.get("kd_cand2_um", 4.5)))
            q_true = float(params.get("quench_binder", params.get("quench_cand2", 0.72)))

            da_280 = (0.032 * c_bsa + 0.0056 * c_trp + 0.0045 * c_decoy + 0.0009 * c_binder + 0.00015 * c_inert) * path_scale
            da_340 = (0.0015 * c_decoy + 0.00022 * c_binder + 0.00004 * c_inert) * path_scale
            a280_sat = 2.45 * math.tanh((0.038 + da_280) / 2.45)
            a340_sat = 2.45 * math.tanh((0.032 + da_340) / 2.45)
            row["abs_280_nm"] = round(
                max(0.006, a280_sat + det_normal([*tag_base, "a280"], 0.007 + 0.018 * a280_sat)), 4
            )
            row["abs_340_nm"] = round(
                max(0.006, a340_sat + det_normal([*tag_base, "a340"], 0.006 + 0.015 * a340_sat)), 4
            )
            row["abs_600_nm"] = round(max(0.006, 0.035 * path_scale + det_normal([*tag_base, "a600"], 0.005)), 4)

            if c_bsa > 1e-9:
                b_term = c_bsa + c_binder + kd_true
                c_hg = 0.5 * (b_term - math.sqrt(max(0.0, b_term * b_term - 4.0 * c_bsa * c_binder)))
                f_bsa = 420.0 * c_bsa * (1.0 - q_true * (c_hg / c_bsa))
            else:
                f_bsa = 0.0
            f_trp = 115.0 * c_trp
            ife_atten = 10.0 ** (-0.5 * (da_280 + da_340))
            fl_age = 0.82 ** age_rounds if age_rounds > 0 else 1.0
            fl_cv = 0.11 if age_rounds > 0 else 0.055
            lamp_gain = max(0.90, min(1.10, 1.0 + det_normal([*round_tag, "lamp"], 0.030)))
            f_true = (18.0 + (f_bsa + f_trp) * fl_age * path_scale * ife_atten) * lamp_gain
            f_noisy = max(2.0, f_true + det_normal([*tag_base, "fl280"], 10.0 + fl_cv * f_true))
            row["fl_280_340_rfu"] = round(f_noisy, 2)

        elif model == "micelle_nilered_formulation":
            # SCIOT-R04: Polymer-surfactant mixed micelle Nile Red solubilization with:
            # - Ethanol solvatochromic false background peak + micelle disruption
            # - High-salt cloud-point phase separation
            # - High-viscosity Polymer_P unmixed stratification penalty when mix_events < 2
            scale = 200.0 / tot
            vp = float(comps.get("Polymer_P", 0.0)) * scale
            vs = float(comps.get("Surfactant_S", 0.0)) * scale
            vn = float(comps.get("NaCl_Salt", 0.0)) * scale
            ve = float(comps.get("Ethanol_Cosolvent", 0.0)) * scale
            vprobe = float(comps.get("NileRed_Probe_10X", 0.0)) * scale

            truth = micelle_nilered_truth(vp, vs, vn, ve, vprobe, params)
            if vp >= 10.0 and bool(params.get("require_viscous_mixing", True)):
                if mix_events == 0:
                    mix_eff, rfu_cv = 0.68, 0.220
                elif mix_events == 1:
                    mix_eff, rfu_cv = 0.86, 0.120
                else:
                    mix_eff, rfu_cv = 1.00, 0.060
            else:
                mix_eff, rfu_cv = 1.00, 0.060

            age_eff = 0.80 ** age_rounds if age_rounds > 0 else 1.0
            if age_rounds > 0:
                rfu_cv = max(rfu_cv, 0.130)

            turb_scatter = 160.0 * max(0.0, truth["turbidity_600"] - 0.08)
            eff_total_rfu = (truth["bg_rfu"] + truth["net_encap_rfu"] * mix_eff + turb_scatter) * age_eff
            lamp_gain = max(0.90, min(1.10, 1.0 + det_normal([*round_tag, "nr_lamp"], 0.030)))
            rfu_true = eff_total_rfu * path_scale * lamp_gain
            rfu_noisy = max(2.0, rfu_true + det_normal([*tag_base, "nr_rfu"], 12.0 + rfu_cv * rfu_true))
            a600_true = truth["turbidity_600"] * path_scale
            a600_noisy = max(0.008, a600_true + det_normal([*tag_base, "nr_600"], 0.008 + 0.030 * a600_true))
            row["fl_550_635_rfu"] = round(rfu_noisy, 2)
            row["abs_600_nm"] = round(a600_noisy, 4)

        else:
            raise ValueError(f"Unsupported plate reader model: {model}")

        filtered_row: Dict[str, Any] = {"well": row["well"], "volume_ul": row["volume_ul"]}
        for ch in active_channels:
            if ch in row:
                filtered_row[ch] = row[ch]
        readings.append(filtered_row)

    headers = (
        ["well", "volume_ul", *active_channels]
        if active_channels
        else (list(readings[0].keys()) if readings else ["well", "volume_ul"])
    )
    csv_lines = [",".join(headers)]
    for item in readings:
        csv_lines.append(",".join(str(item[k]) for k in headers if k in item))

    return {
        "slot": str(read_slot),
        "model": model,
        "channels": active_channels,
        "well_count": len(readings),
        "readings": readings,
        "csv": "\n".join(csv_lines) + "\n",
        "volume_warnings": volume_warnings,
    }

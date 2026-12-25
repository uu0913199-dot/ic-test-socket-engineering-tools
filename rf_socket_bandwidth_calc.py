#!/usr/bin/env python3
"""RF & High-Speed SerDes IC Test Socket Bandwidth, Inductance & S21 Sizer.

Zero-dependency engineering helper for RF, 5G FR1/FR2, Wi-Fi 7, radar IF/mmWave,
and high-speed PCIe / SerDes IC test sockets. Uses exact 2-port complex ABCD-to-S
parameter conversion (series contact self-inductance + PEEK/Torlon dielectric
shunt capacitance) to estimate:
  - Series contact self-inductance L (nH) and shunt capacitance C (pF)
  - Insertion loss |S21| (dB) and return loss |S11| (dB) at target frequency
  - -1 dB and -3 dB analog bandwidths (GHz) and quarter-wave resonance (GHz)
  - Contact architecture selection (standard spring probe, short-barrel RF probe,
    conductive elastomer, or 50-Ohm coaxial GSG shielded probe block)
"""
from __future__ import annotations

import argparse
import cmath
import json
import math
import sys
from dataclasses import asdict, dataclass

CONTACT_PROFILES: dict[str, dict[str, object]] = {
    "standard_probe": {
        "label": "Standard Spring Probe (3.0-4.0 mm compressed height, G-S-G return)",
        "default_height_mm": 3.20,
        "inductance_nh_per_mm": 0.52,
        "base_cap_pf": 0.22,
        "eps_eff": 2.35,
        "matched_coax": False,
        "gsg_recommendation": "1:1 or 2:1 signal-to-ground pin assignment around perimeter",
    },
    "short_barrel_probe": {
        "label": "Short-Barrel Fine-Pitch RF Spring Probe (1.4-2.2 mm working height)",
        "default_height_mm": 1.80,
        "inductance_nh_per_mm": 0.54,
        "base_cap_pf": 0.16,
        "eps_eff": 2.25,
        "matched_coax": False,
        "gsg_recommendation": "G-S-G coplanar ground return probes on adjacent balls/pads",
    },
    "elastomer": {
        "label": "Anisotropic Conductive Elastomer Interposer (0.4-0.8 mm compressed)",
        "default_height_mm": 0.55,
        "inductance_nh_per_mm": 0.34,
        "base_cap_pf": 0.11,
        "eps_eff": 2.50,
        "matched_coax": False,
        "gsg_recommendation": "Gold-plated flat PCB pads (<= 0.03 mm coplanarity) + G-S-G pattern",
    },
    "coaxial_shielded": {
        "label": "50-Ohm Impedance-Matched Coaxial / Metal-Block GSG Probe",
        "default_height_mm": 2.20,
        "inductance_nh_per_mm": 0.25,
        "base_cap_pf": 0.10,
        "eps_eff": 2.05,
        "matched_coax": True,
        "gsg_recommendation": "360-deg metal ground-block bore (PTFE/air sleeve) tied to top/bottom GND planes",
    },
}

ARCHITECTURE_ORDER: tuple[str, ...] = (
    "standard_probe",
    "short_barrel_probe",
    "elastomer",
    "coaxial_shielded",
)


@dataclass(frozen=True)
class RfBandwidthResult:
    """Indicative RF / SerDes socket contact parasitic and bandwidth summary."""

    selected_contact_type: str
    contact_label: str
    target_freq_ghz: float
    datarate_gbps: float | None
    modulation: str
    pitch_mm: float
    z0_ohm: float
    compressed_height_mm: float
    est_inductance_nh: float
    est_capacitance_pf: float
    insertion_loss_db_at_target: float
    return_loss_db_at_target: float
    bandwidth_1db_ghz: float
    bandwidth_3db_ghz: float
    quarter_wave_resonance_ghz: float
    max_recommended_nrz_gbps: float
    max_recommended_pam4_gbps: float
    status: str
    gsg_grounding_note: str
    housing_dielectric_note: str
    rfq_checklist: tuple[str, ...]
    warnings: tuple[str, ...]


def _s_params_db(
    freq_ghz: float,
    inductance_nh: float,
    capacitance_pf: float,
    height_mm: float,
    z0_ohm: float,
    matched_coax: bool,
) -> tuple[float, float]:
    """Return (insertion_loss_positive_dB, return_loss_positive_dB) at freq_ghz."""
    if freq_ghz <= 1e-6:
        return 0.0, 60.0

    if matched_coax:
        # Impedance-controlled coaxial bore: skin-effect + PTFE/PEEK loss + launch transition
        cond_loss_db = 0.042 * math.sqrt(freq_ghz) * height_mm
        diel_loss_db = 0.0045 * freq_ghz * height_mm
        # Residual launch discontinuity (~0.055 nH + ~0.025 pF per transition pair)
        w = 2.0 * math.pi * freq_ghz * 1e9
        l_res = 0.065e-9
        c_res = 0.028e-12
        a, b, c_mat, d = _pi_abcd(w, l_res, c_res)
        s21_mag, s11_mag = _abcd_to_s_mag(a, b, c_mat, d, z0_ohm)
        mismatch_il_db = -20.0 * math.log10(max(s21_mag, 1e-9))
        il_db = cond_loss_db + diel_loss_db + mismatch_il_db
        rl_db = -20.0 * math.log10(max(min(s11_mag, 0.999999), 1e-4))
        return round(il_db, 3), round(rl_db, 2)

    w = 2.0 * math.pi * freq_ghz * 1e9
    l_h = inductance_nh * 1e-9
    c_f = capacitance_pf * 1e-12
    a, b, c_mat, d = _pi_abcd(w, l_h, c_f)
    s21_mag, s11_mag = _abcd_to_s_mag(a, b, c_mat, d, z0_ohm)
    # Add mild conductor resistive skin loss (dB)
    skin_loss_db = 0.018 * math.sqrt(freq_ghz) * height_mm
    il_db = -20.0 * math.log10(max(s21_mag, 1e-9)) + skin_loss_db
    rl_db = -20.0 * math.log10(max(min(s11_mag, 0.999999), 1e-4))
    return round(il_db, 3), round(rl_db, 2)


def _pi_abcd(w: float, l_h: float, c_f: float) -> tuple[complex, complex, complex, complex]:
    """Symmetric C/2 - L - C/2 pi-network ABCD matrix."""
    y_half = 1j * w * (0.5 * c_f)
    z_ser = 1j * w * l_h
    a = 1.0 + z_ser * y_half
    b = z_ser
    c_mat = y_half * (2.0 + z_ser * y_half)
    d = a
    return a, b, c_mat, d


def _abcd_to_s_mag(
    a: complex, b: complex, c_mat: complex, d: complex, z0: float
) -> tuple[float, float]:
    denom = a + (b / z0) + (c_mat * z0) + d
    s21 = 2.0 / denom
    s11 = (a + (b / z0) - (c_mat * z0) - d) / denom
    return abs(s21), abs(s11)


def _find_bandwidth_ghz(
    threshold_db: float,
    inductance_nh: float,
    capacitance_pf: float,
    height_mm: float,
    z0_ohm: float,
    matched_coax: bool,
    f_cap_ghz: float,
) -> float:
    lo = 0.01
    hi = max(f_cap_ghz, 0.5)
    il_hi, _ = _s_params_db(hi, inductance_nh, capacitance_pf, height_mm, z0_ohm, matched_coax)
    if il_hi <= threshold_db:
        return round(hi, 2)
    for _ in range(36):
        mid = 0.5 * (lo + hi)
        il_mid, _ = _s_params_db(mid, inductance_nh, capacitance_pf, height_mm, z0_ohm, matched_coax)
        if il_mid <= threshold_db:
            lo = mid
        else:
            hi = mid
    return round(0.5 * (lo + hi), 2)


def _estimate_parasitics(
    profile_key: str, height_mm: float, pitch_mm: float
) -> tuple[float, float, float]:
    prof = CONTACT_PROFILES[profile_key]
    l_per_mm = float(prof["inductance_nh_per_mm"])
    # Include PCB-pad + DUT-terminal transition loop parasitic on unshielded launches
    launch_l_nh = 0.0 if prof["matched_coax"] else 0.10
    launch_c_pf = 0.0 if prof["matched_coax"] else 0.06
    pitch_factor_c = max(0.75, min(1.45, 0.50 / max(pitch_mm, 0.25)))
    l_nh = round(height_mm * l_per_mm + launch_l_nh, 3)
    c_pf = round(
        (float(prof["base_cap_pf"]) * (0.7 + 0.3 * (height_mm / float(prof["default_height_mm"]))) + launch_c_pf)
        * (1.0 if prof["matched_coax"] else pitch_factor_c),
        3,
    )
    eps_eff = float(prof["eps_eff"])
    if prof["matched_coax"]:
        # Impedance-matched coaxial line avoids longitudinal lambda/4 open resonance;
        # upper modal limit is micro-coax TE11 waveguide cutoff (mean bore diameter ~0.85 mm)
        d_mean_mm = 0.85
        f_qw_ghz = round(299.792458 / (math.pi * d_mean_mm * math.sqrt(eps_eff)), 2)
    else:
        # Unmatched lumped contact quarter-wave self-resonance: f_qw = c0 / (4 * h * sqrt(eps_eff))
        f_qw_ghz = round(299.792458 / (4.0 * height_mm * math.sqrt(eps_eff)), 2)
    return l_nh, c_pf, f_qw_ghz


def evaluate_rf_socket(
    *,
    freq_ghz: float | None = None,
    datarate_gbps: float | None = None,
    modulation: str = "nrz",
    contact_type: str = "auto",
    contact_height_mm: float | None = None,
    pitch_mm: float = 0.50,
    z0_ohm: float = 50.0,
) -> RfBandwidthResult:
    """Evaluate RF / high-speed SerDes IC test socket bandwidth and contact choice."""
    mod = modulation.strip().lower()
    if mod not in ("nrz", "pam4"):
        raise ValueError("modulation must be 'nrz' or 'pam4'")
    if pitch_mm <= 0:
        raise ValueError("pitch_mm must be > 0")
    if z0_ohm <= 0:
        raise ValueError("z0_ohm must be > 0")
    if contact_height_mm is not None and contact_height_mm <= 0:
        raise ValueError("contact_height_mm must be > 0")

    derived_freq = 0.0
    if datarate_gbps is not None:
        if datarate_gbps <= 0:
            raise ValueError("datarate_gbps must be > 0")
        # Symbol rate: NRZ = 1 bit/UI, PAM4 = 2 bits/UI; size analog knee to ~0.75 * symbol_rate (1.5x Nyquist)
        symbol_rate_gbaud = datarate_gbps if mod == "nrz" else (0.5 * datarate_gbps)
        derived_freq = round(0.75 * symbol_rate_gbaud, 3)

    if freq_ghz is not None:
        if freq_ghz <= 0:
            raise ValueError("freq_ghz must be > 0")
        target_f = max(freq_ghz, derived_freq)
    elif derived_freq > 0:
        target_f = derived_freq
    else:
        target_f = 6.0

    ct = contact_type.strip().lower()
    if ct != "auto" and ct not in CONTACT_PROFILES:
        raise ValueError(f"Unknown contact_type '{contact_type}'")

    chosen = ct
    if ct == "auto":
        chosen = ARCHITECTURE_ORDER[-1]
        for cand in ARCHITECTURE_ORDER:
            if cand == "standard_probe" and pitch_mm < 0.40:
                continue
            h_cand = contact_height_mm if contact_height_mm is not None else float(CONTACT_PROFILES[cand]["default_height_mm"])
            l_c, c_c, f_qw_c = _estimate_parasitics(cand, h_cand, pitch_mm)
            il_c, rl_c = _s_params_db(
                target_f, l_c, c_c, h_cand, z0_ohm, bool(CONTACT_PROFILES[cand]["matched_coax"])
            )
            if il_c <= 1.0 and rl_c >= 12.0 and target_f <= 0.65 * f_qw_c:
                chosen = cand
                break

    prof = CONTACT_PROFILES[chosen]
    h_mm = round(
        contact_height_mm if contact_height_mm is not None else float(prof["default_height_mm"]),
        3,
    )
    matched = bool(prof["matched_coax"])
    l_nh, c_pf, f_qw_ghz = _estimate_parasitics(chosen, h_mm, pitch_mm)
    il_db, rl_db = _s_params_db(target_f, l_nh, c_pf, h_mm, z0_ohm, matched)

    # Cap usable analog bandwidth below 0.75 * quarter-wave resonance (and 60 GHz ceiling)
    f_cap = min(60.0, round(0.75 * f_qw_ghz, 2))
    bw_1db = _find_bandwidth_ghz(1.0, l_nh, c_pf, h_mm, z0_ohm, matched, f_cap)
    bw_3db = _find_bandwidth_ghz(3.0, l_nh, c_pf, h_mm, z0_ohm, matched, f_cap)

    # Max recommended SerDes rate based on -1 dB bandwidth covering 0.75 * symbol_rate
    max_gbaud = bw_1db / 0.75
    max_nrz_gbps = round(max_gbaud, 1)
    max_pam4_gbps = round(2.0 * max_gbaud, 1)

    warnings: list[str] = []
    if il_db <= 1.0 and rl_db >= 12.0 and target_f <= 0.65 * f_qw_ghz:
        status = "PASS_LOW_LOSS"
    elif il_db <= 3.0 and target_f <= 0.80 * f_qw_ghz:
        status = "MARGINAL_DEEMBED_REQUIRED"
        warnings.append(
            f"Insertion loss at {target_f:.2f} GHz is {il_db:.2f} dB (return loss {rl_db:.1f} dB); "
            "fixture 2x-thru / TRL de-embedding or a shorter/coaxial contact path is recommended."
        )
    else:
        status = "UPGRADE_ARCHITECTURE_RECOMMENDED"
        warnings.append(
            f"Contact loss ({il_db:.2f} dB) or quarter-wave resonance ({f_qw_ghz:.1f} GHz) limits operation at "
            f"{target_f:.2f} GHz; consider coaxial_shielded or ultra-thin elastomer contacts."
        )

    if pitch_mm < 0.40 and chosen in ("standard_probe", "coaxial_shielded"):
        warnings.append(
            f"Fine terminal pitch ({pitch_mm:.2f} mm) restricts probe outer barrel diameter; verify staggered G-S-G ground bores or conductive elastomer compatibility."
        )
    if chosen == "elastomer":
        warnings.append(
            "Elastomer interposers require strict PCB pad coplanarity (<= 0.03 mm), gold finish (ENIG/ENEPIG/hard Au), and higher per-contact clamping pressure than pogo pins."
        )

    if target_f >= 15.0 or chosen == "coaxial_shielded":
        dielectric_note = (
            "Machined brass/aluminum ground block with virgin PTFE (Dk ~2.1, Df ~0.0002) or low-loss PEEK 450G "
            "insulator sleeves around critical RF signal pins."
        )
    else:
        dielectric_note = (
            "CNC-machined unfilled PEEK 450G (Dk ~3.2, Df ~0.003) or ceramic-filled PEEK guide plates with relieved air pockets around high-speed differential pairs."
        )

    checklist = (
        f"Pinout & net table marking critical RF / SerDes lanes (target {target_f:.2f} GHz, Z0={z0_ohm:g} Ohm) vs. DC/digital pins",
        "Adjacent G-S-G or G-S-S-G ground pin locations around every high-speed net for return-current loop control",
        "Target insertion-loss (S21), return-loss (S11), and NEXT/FEXT crosstalk thresholds plus VNA calibration method (SOLT / TRL / 2x-thru)",
        f"DUT package outline drawing (POD) with terminal pitch ({pitch_mm:.2f} mm), ball/pad metallurgy, and z-height tolerance",
        "Load-board PCB stack-up (Rogers / Megtron-6 / Tachyon top layer), pad finish (ENEPIG / hard gold), and coaxial launch keep-out",
        "Operating temperature range, expected insertion-cycle count, and manual vs. pneumatic handler actuation interface",
    )

    return RfBandwidthResult(
        selected_contact_type=chosen,
        contact_label=str(prof["label"]),
        target_freq_ghz=round(target_f, 3),
        datarate_gbps=round(datarate_gbps, 3) if datarate_gbps is not None else None,
        modulation=mod.upper(),
        pitch_mm=round(pitch_mm, 3),
        z0_ohm=round(z0_ohm, 2),
        compressed_height_mm=h_mm,
        est_inductance_nh=l_nh,
        est_capacitance_pf=c_pf,
        insertion_loss_db_at_target=il_db,
        return_loss_db_at_target=rl_db,
        bandwidth_1db_ghz=bw_1db,
        bandwidth_3db_ghz=bw_3db,
        quarter_wave_resonance_ghz=f_qw_ghz,
        max_recommended_nrz_gbps=max_nrz_gbps,
        max_recommended_pam4_gbps=max_pam4_gbps,
        status=status,
        gsg_grounding_note=str(prof["gsg_recommendation"]),
        housing_dielectric_note=dielectric_note,
        rfq_checklist=checklist,
        warnings=tuple(warnings),
    )


def _format_human(res: RfBandwidthResult) -> str:
    lines = [
        "=== RF & High-Speed SerDes IC Test Socket Bandwidth Sizer ===",
        f"Contact Architecture : {res.contact_label} [{res.selected_contact_type}]",
        f"Target Frequency     : {res.target_freq_ghz:.2f} GHz"
        + (
            f" (derived/checked with {res.datarate_gbps:g} Gbps {res.modulation})"
            if res.datarate_gbps is not None
            else ""
        ),
        f"Pitch / System Z0    : {res.pitch_mm:.2f} mm pitch | {res.z0_ohm:g} Ohm single-ended",
        f"Compressed Height    : {res.compressed_height_mm:.2f} mm",
        f"Est. Self-Inductance : {res.est_inductance_nh:.3f} nH",
        f"Est. Shunt Cap.      : {res.est_capacitance_pf:.3f} pF",
        f"Loss @ {res.target_freq_ghz:.2f} GHz      : |S21| = -{res.insertion_loss_db_at_target:.2f} dB | |S11| Return Loss = {res.return_loss_db_at_target:.1f} dB",
        f"Analog Bandwidths    : -1 dB BW = {res.bandwidth_1db_ghz:.2f} GHz | -3 dB BW = {res.bandwidth_3db_ghz:.2f} GHz | lambda/4 Resonance = {res.quarter_wave_resonance_ghz:.1f} GHz",
        f"Indicative SerDes    : up to ~{res.max_recommended_nrz_gbps:.1f} Gbps NRZ / ~{res.max_recommended_pam4_gbps:.1f} Gbps PAM4",
        f"Evaluation Status    : {res.status}",
        f"Grounding Topology   : {res.gsg_grounding_note}",
        f"Dielectric & Housing : {res.housing_dielectric_note}",
    ]
    if res.warnings:
        lines.append("\nEngineering Warnings:")
        for w in res.warnings:
            lines.append(f"  ! {w}")
    lines.append("\nRF / High-Speed Socket RFQ Checklist:")
    for idx, item in enumerate(res.rfq_checklist, 1):
        lines.append(f"  {idx}. {item}")
    lines.append(
        "\nInteractive calculator & 54-package STEP/DXF/KiCad library:\n"
        "  - https://fasticsocket.com/specs#rf-power-calculator\n"
        "  - https://fasticsocket.com/footprints\n"
        "  - https://doi.org/10.5281/zenodo.25623467"
    )
    return "\n".join(lines)


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="rf-socket-bandwidth-calc",
        description="Estimate IC test socket contact inductance, S21/S11 loss, and -1 dB / -3 dB RF bandwidth.",
    )
    p.add_argument("--freq-ghz", type=float, default=None, help="Target max analog / RF frequency in GHz (e.g. 6, 14, 28)")
    p.add_argument("--datarate-gbps", type=float, default=None, help="Optional digital SerDes lane rate in Gbps (e.g. 32, 56, 112)")
    p.add_argument("--modulation", choices=["nrz", "pam4"], default="nrz", help="Digital modulation when --datarate-gbps is set (default: nrz)")
    p.add_argument(
        "--contact-type",
        choices=["auto", *ARCHITECTURE_ORDER],
        default="auto",
        help="Contact architecture to evaluate, or 'auto' to pick lowest-complexity low-loss option (default: auto)",
    )
    p.add_argument("--contact-height-mm", type=float, default=None, help="Override compressed contact signal path length in mm")
    p.add_argument("--pitch-mm", type=float, default=0.50, help="Terminal / ball pitch in mm (default: 0.50)")
    p.add_argument("--z0-ohm", type=float, default=50.0, help="Single-ended characteristic impedance in Ohms (default: 50)")
    p.add_argument("--json", action="store_true", help="Emit JSON output")
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        res = evaluate_rf_socket(
            freq_ghz=args.freq_ghz,
            datarate_gbps=args.datarate_gbps,
            modulation=args.modulation,
            contact_type=args.contact_type,
            contact_height_mm=args.contact_height_mm,
            pitch_mm=args.pitch_mm,
            z0_ohm=args.z0_ohm,
        )
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2

    if args.json:
        print(json.dumps(asdict(res), indent=2))
    else:
        print(_format_human(res))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

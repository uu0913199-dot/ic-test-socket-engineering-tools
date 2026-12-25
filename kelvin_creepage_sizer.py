#!/usr/bin/env python3
"""4-Wire Kelvin Power Test Socket Current, Force-Probe & Creepage Sizer.

Zero-dependency engineering helper for SiC MOSFET, GaN HEMT, IGBT, and power
module test fixtures (TO-247-4L, TO-247-3L, TOLL-8L, D2PAK-7L, DPAK-3L,
LFPAK56). Pre-screens 2-wire vs. 4-wire Kelvin RDS(on) measurement error,
parallel Te-Cu Force probe count, IEC-oriented air clearance & surface creepage
targets, milled PEEK anti-creepage barrier depth, and verified PCB keep-outs.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from dataclasses import asdict, dataclass

PACKAGE_SPECS: dict[str, dict[str, object]] = {
    "TO-247-4L": {
        "body_mm": "16.0 x 21.0",
        "keepout_mm": "38.0 x 43.0",
        "mounting": "4x M3 (d=3.2 mm @ 32.0 x 37.0 mm)",
        "default_gap_mm": 2.00,
        "has_kelvin_source": True,
    },
    "TO-247-3L": {
        "body_mm": "16.0 x 21.0",
        "keepout_mm": "38.0 x 43.0",
        "mounting": "4x M3 (d=3.2 mm @ 32.0 x 37.0 mm)",
        "default_gap_mm": 3.20,
        "has_kelvin_source": False,
    },
    "TOLL-8L": {
        "body_mm": "10.0 x 11.7",
        "keepout_mm": "32.0 x 33.7",
        "mounting": "4x M3 (d=3.2 mm @ 26.0 x 27.7 mm)",
        "default_gap_mm": 0.70,
        "has_kelvin_source": True,
    },
    "D2PAK-7L": {
        "body_mm": "10.2 x 15.2",
        "keepout_mm": "32.2 x 37.2",
        "mounting": "4x M3 (d=3.2 mm @ 26.2 x 31.2 mm)",
        "default_gap_mm": 0.75,
        "has_kelvin_source": True,
    },
    "DPAK-3L": {
        "body_mm": "6.6 x 10.0",
        "keepout_mm": "28.6 x 32.0",
        "mounting": "4x M3 (d=3.2 mm @ 22.6 x 26.0 mm)",
        "default_gap_mm": 1.50,
        "has_kelvin_source": False,
    },
    "LFPAK56": {
        "body_mm": "5.0 x 6.0",
        "keepout_mm": "27.0 x 28.0",
        "mounting": "4x M2.5 (d=2.7 mm @ 21.0 x 22.0 mm)",
        "default_gap_mm": 0.65,
        "has_kelvin_source": False,
    },
    "CUSTOM": {
        "body_mm": "Per POD drawing",
        "keepout_mm": "Size via pcb-keepout-rfq --package TO_POWER",
        "mounting": "4x M2.5 or 4x M3 per board layout",
        "default_gap_mm": 2.00,
        "has_kelvin_source": True,
    },
}

CTI_MULTIPLIERS: dict[str, float] = {
    "I": 1.00,     # CTI >= 600 (PTFE / specialized ceramics)
    "II": 1.20,    # 400 <= CTI < 600
    "IIIa": 1.45,  # 175 <= CTI < 400 (unfilled PEEK 450G / Ultem)
}


@dataclass(frozen=True)
class KelvinCreepageResult:
    """Indicative 4-wire Kelvin power & dielectric creepage sizing summary."""

    package: str
    voltage_v: float
    continuous_current_a: float
    pulse_current_a: float
    duty_cycle: float
    effective_rms_a: float
    lead_gap_mm: float
    cti_group: str
    pollution_degree: int
    rds_target_mohm: float
    est_two_wire_error_pct: float
    min_air_clearance_mm: float
    min_surface_creepage_mm: float
    anti_creepage_barrier_required: bool
    min_barrier_rib_depth_mm: float
    min_force_probes_per_pole: int
    contact_architecture: str
    kelvin_sense_topology: str
    catalog_keepout_mm: str
    catalog_mounting: str
    rfq_checklist: tuple[str, ...]
    warnings: tuple[str, ...]


def _interp_clearance_mm(voltage_v: float, pollution_degree: int) -> float:
    anchors = [
        (0.0, 0.40),
        (100.0, 0.60),
        (300.0, 1.60),
        (600.0, 3.20),
        (1000.0, 5.50),
        (1200.0, 6.80),
        (1700.0, 9.20),
        (3000.0, 16.50),
    ]
    base = anchors[-1][1]
    for i in range(len(anchors) - 1):
        v0, c0 = anchors[i]
        v1, c1 = anchors[i + 1]
        if v0 <= voltage_v <= v1:
            t = (voltage_v - v0) / (v1 - v0) if v1 > v0 else 0.0
            base = c0 + t * (c1 - c0)
            break
    pd_factor = 1.0 if pollution_degree == 1 else 1.15
    return round(base * pd_factor, 2)


def _interp_base_creepage_mm(voltage_v: float, pollution_degree: int) -> float:
    anchors = [
        (0.0, 0.60),
        (100.0, 1.10),
        (300.0, 2.50),
        (600.0, 4.80),
        (1000.0, 7.60),
        (1200.0, 9.20),
        (1700.0, 12.60),
        (3000.0, 22.00),
    ]
    base = anchors[-1][1]
    for i in range(len(anchors) - 1):
        v0, c0 = anchors[i]
        v1, c1 = anchors[i + 1]
        if v0 <= voltage_v <= v1:
            t = (voltage_v - v0) / (v1 - v0) if v1 > v0 else 0.0
            base = c0 + t * (c1 - c0)
            break
    pd_factor = 0.85 if pollution_degree == 1 else 1.00
    return base * pd_factor


def size_kelvin_power_socket(
    *,
    voltage_v: float,
    current_a: float,
    pulse_a: float = 0.0,
    duty: float = 1.0,
    package: str = "TO-247-4L",
    lead_gap_mm: float | None = None,
    cti_group: str = "IIIa",
    pollution_degree: int = 2,
    per_pin_current_a: float = 12.0,
    rds_target_mohm: float = 15.0,
) -> KelvinCreepageResult:
    """Return preliminary 4-wire Kelvin Force/Sense and anti-creepage sizing."""
    pkg_key = package.upper()
    if pkg_key not in PACKAGE_SPECS:
        raise ValueError(f"package must be one of {sorted(PACKAGE_SPECS)}")
    if cti_group not in CTI_MULTIPLIERS:
        raise ValueError(f"cti_group must be one of {sorted(CTI_MULTIPLIERS)}")
    if isinstance(pollution_degree, bool) or pollution_degree not in (1, 2):
        raise ValueError("pollution_degree must be 1 or 2")
    if not 10.0 <= voltage_v <= 3000.0:
        raise ValueError("voltage_v must be between 10 and 3000 V")
    if not 0.1 <= current_a <= 400.0:
        raise ValueError("current_a must be between 0.1 and 400 A")
    if not 0.0 <= pulse_a <= 1200.0:
        raise ValueError("pulse_a must be between 0 and 1200 A")
    if not 0.001 <= duty <= 1.0:
        raise ValueError("duty must be between 0.001 and 1.0")
    if not 2.0 <= per_pin_current_a <= 50.0:
        raise ValueError("per_pin_current_a must be between 2.0 and 50.0 A")
    if not 0.5 <= rds_target_mohm <= 5000.0:
        raise ValueError("rds_target_mohm must be between 0.5 and 5000.0 mOhm")

    spec = PACKAGE_SPECS[pkg_key]
    gap = float(spec["default_gap_mm"]) if lead_gap_mm is None else float(lead_gap_mm)
    if not 0.20 <= gap <= 25.0:
        raise ValueError("lead_gap_mm must be between 0.20 and 25.0 mm")

    peak_pulse = max(current_a, pulse_a)
    eff_rms = round(max(current_a, peak_pulse * math.sqrt(duty)), 2)
    min_force_pins = max(1, math.ceil(eff_rms / per_pin_current_a))

    # Representative ~25 mOhm 2-wire shared probe + PCB trace loop resistance
    two_wire_err_pct = round((25.0 / rds_target_mohm) * 100.0, 1)

    min_clr = _interp_clearance_mm(voltage_v, pollution_degree)
    min_crp = round(_interp_base_creepage_mm(voltage_v, pollution_degree) * CTI_MULTIPLIERS[cti_group], 2)

    barrier_req = gap < min_crp
    if barrier_req:
        # A milled dielectric rib or slot adds ~2x its height/depth to the surface path
        rib_depth = round(max(1.0, (min_crp - gap) / 2.0 + 0.8), 2)
    else:
        rib_depth = 0.0

    warnings: list[str] = []
    if gap < min_clr:
        warnings.append(
            f"Straight-line lead air gap ({gap:g} mm) is tighter than target air clearance ({min_clr:.2f} mm) at {voltage_v:g} V: "
            "interleave an insulating PEEK dielectric rib between HV Drain and adjacent Source/Gate terminals, or evaluate dielectric fluid/potting."
        )
    elif barrier_req:
        warnings.append(
            f"Flat insulator gap ({gap:g} mm) is shorter than target surface creepage ({min_crp:.2f} mm): "
            f"machine anti-creepage PEEK barrier slots/ribs (>= {rib_depth:.2f} mm height/depth) between HV and LV probe rows."
        )

    if peak_pulse >= 80.0 or min_force_pins >= 4:
        contact_arch = (
            f"{min_force_pins}x parallel Tellurium-Copper (Te-Cu) multi-crown Force probes or contoured copper-alloy "
            "Kelvin contact blades per high-current pole + 1x isolated low-current Sense probe"
        )
    else:
        contact_arch = (
            f"{min_force_pins}x high-current Te-Cu multi-crown Force probe(s) per power pole + "
            "1x independent precious-metal-plated Kelvin Sense probe"
        )

    if bool(spec["has_kelvin_source"]):
        kelvin_topo = (
            "True 4-wire Drain/Source Force+Sense plus isolated Kelvin-Source (KS) gate-drive return "
            "to decouple common-source di/dt inductance during fast SiC/GaN switching."
        )
    else:
        kelvin_topo = (
            "Split Force + Sense probe pairs landing directly on the power lead/tab shoulder near the package body "
            f"(eliminating ~{two_wire_err_pct:.1f}% 2-wire contact-resistance error at {rds_target_mohm:g} mOhm target RDS(on))."
        )

    if eff_rms >= 35.0:
        warnings.append(
            f"Effective RMS current ({eff_rms:.1f} A) produces significant I^2R heating: specify an open bottom heatsink window "
            "or isolated thermal clamp block on the rear Drain tab and heavy-copper (>= 2-4 oz) interface PCB planes."
        )

    rfq_checklist = (
        f"1. Device P/N and dimensioned POD PDF ({pkg_key}, lead pitch/asymmetry & rear-tab electrical potential)",
        f"2. Peak blocking voltage ({voltage_v:g} V), dielectric-withstand test voltage, dwell time & leakage limit",
        f"3. Continuous current ({current_a:g} A), peak pulse current ({peak_pulse:g} A), pulse width & duty cycle ({duty:g})",
        "4. Measurement mode (static RDS(on), double-pulse switching di/dt, or HTRB / H3TRB reliability chamber)",
        "5. Target PCB footprint / milled anti-creepage PCB slots, heatsink cooling interface & socket quantity",
    )

    return KelvinCreepageResult(
        package=pkg_key,
        voltage_v=voltage_v,
        continuous_current_a=current_a,
        pulse_current_a=peak_pulse,
        duty_cycle=duty,
        effective_rms_a=eff_rms,
        lead_gap_mm=gap,
        cti_group=cti_group,
        pollution_degree=pollution_degree,
        rds_target_mohm=rds_target_mohm,
        est_two_wire_error_pct=two_wire_err_pct,
        min_air_clearance_mm=min_clr,
        min_surface_creepage_mm=min_crp,
        anti_creepage_barrier_required=barrier_req,
        min_barrier_rib_depth_mm=rib_depth,
        min_force_probes_per_pole=min_force_pins,
        contact_architecture=contact_arch,
        kelvin_sense_topology=kelvin_topo,
        catalog_keepout_mm=str(spec["keepout_mm"]),
        catalog_mounting=str(spec["mounting"]),
        rfq_checklist=rfq_checklist,
        warnings=tuple(warnings),
    )


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Size 4-wire Kelvin Force/Sense power socket contacts, anti-creepage PEEK barriers, and PCB keep-outs.",
    )
    parser.add_argument("--voltage-v", type=float, required=True, help="Peak blocking / test voltage in V (10..3000)")
    parser.add_argument("--current-a", type=float, required=True, help="Continuous or RMS load current in A (0.1..400)")
    parser.add_argument("--pulse-a", type=float, default=0.0, help="Peak pulsed current in A (0..1200, default: continuous)")
    parser.add_argument("--duty", type=float, default=1.0, help="Pulse duty cycle (0.001..1.0, default: 1.0)")
    parser.add_argument(
        "--package",
        default="TO-247-4L",
        choices=sorted(PACKAGE_SPECS),
        help="Power package preset (default: TO-247-4L)",
    )
    parser.add_argument("--lead-gap-mm", type=float, default=None, help="Override edge-to-edge HV/LV lead gap in mm")
    parser.add_argument("--cti-group", default="IIIa", choices=sorted(CTI_MULTIPLIERS), help="Insulator CTI group (default: IIIa for PEEK)")
    parser.add_argument("--pollution-degree", type=int, default=2, choices=[1, 2], help="Pollution degree (1 or 2, default: 2)")
    parser.add_argument("--per-pin-a", type=float, default=12.0, help="Conservative continuous A per Force probe (default: 12.0)")
    parser.add_argument("--rds-mohm", type=float, default=15.0, help="Target device RDS(on) in mOhm (default: 15.0)")
    parser.add_argument("--json", action="store_true", help="Print structured JSON output")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)
    try:
        res = size_kelvin_power_socket(
            voltage_v=args.voltage_v,
            current_a=args.current_a,
            pulse_a=args.pulse_a,
            duty=args.duty,
            package=args.package,
            lead_gap_mm=args.lead_gap_mm,
            cti_group=args.cti_group,
            pollution_degree=args.pollution_degree,
            per_pin_current_a=args.per_pin_a,
            rds_target_mohm=args.rds_mohm,
        )
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2

    if args.json:
        print(json.dumps(asdict(res), indent=2))
        return 0

    lines = [
        "4-Wire Kelvin Power & Creepage Sizing (Indicative)",
        "-" * 54,
        f"Package     : {res.package} | Keep-Out: {res.catalog_keepout_mm} mm | {res.catalog_mounting}",
        f"Electrical  : {res.voltage_v:g} V | {res.continuous_current_a:g} A cont | {res.pulse_current_a:g} A peak (eff RMS {res.effective_rms_a:.2f} A)",
        f"2-Wire Err  : ~{res.est_two_wire_error_pct:.1f}% error on {res.rds_target_mohm:g} mOhm RDS(on) without 4-wire Kelvin Sense",
        f"Dielectric  : Air clearance >= {res.min_air_clearance_mm:.2f} mm | Surface creepage >= {res.min_surface_creepage_mm:.2f} mm (CTI {res.cti_group}, PD{res.pollution_degree})",
        f"PEEK Rib    : {'REQUIRED (>= ' + f'{res.min_barrier_rib_depth_mm:.2f} mm rib/slot depth)' if res.anti_creepage_barrier_required else 'Flat gap sufficient'} (lead gap {res.lead_gap_mm:g} mm)",
        f"Contacts    : {res.contact_architecture}",
        f"Kelvin Loop : {res.kelvin_sense_topology}",
        "RFQ Inputs  :",
    ]
    lines.extend(f"  {item}" for item in res.rfq_checklist)
    if res.warnings:
        lines.append("Warnings    :")
        lines.extend(f"  - {w}" for w in res.warnings)
    lines.append("Hubs        : https://fasticsocket.com/products/high-voltage-high-current-test-sockets")
    lines.append("              https://fasticsocket.com/specs#rf-power-calculator")
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

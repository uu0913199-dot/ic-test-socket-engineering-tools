#!/usr/bin/env python3
"""Large-BGA / FCBGA Load-Board PCB Flexural Bow & SUS304 Backing-Stiffener Sizer.

Zero-dependency solid-mechanics CLI for post-silicon bring-up, ATE load-board,
and burn-in socket layouts. Evaluates:
  - Total spring-probe clamping force F_total (gf, kgf, N)
  - Unbacked bare FR4 PCB center flexural deflection delta_FR4 (mm) and
    percentage of rated spring-probe working travel lost at center balls
  - Unbonded dual-plate composite flexural rigidity (EI)_eq when bolted with an
    underside SUS304 stainless-steel backing stiffener (+ insulating Mylar sheet)
  - Stiffened center deflection delta_stiffened (mm), stiffening factor (X),
    and outer-vs-center solder-ball stroke-loss risk classification:
      * PASS
      * MARGINAL
      * HIGH_OPEN_RISK — ADD >=4mm SUS304 BACKING STIFFENER
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from dataclasses import asdict, dataclass

STANDARD_PLATE_GAUGES_MM: tuple[float, ...] = (2.0, 3.0, 4.0, 5.0, 6.0, 8.0, 10.0, 12.0)
ACTIVE_ARRAY_SPAN_RATIO: float = 0.56  # Typical BGA active ball-array width vs. bolt-to-bolt span


@dataclass(frozen=True)
class BgaStiffenerBowResult:
    """Analytical flexural bow and backing-stiffener evaluation summary."""

    pin_count: int
    force_gf_per_pin: float
    span_mm: float
    pcb_thickness_mm: float
    pcb_width_mm: float
    pcb_modulus_gpa: float
    stiffener_thickness_mm: float
    stiffener_modulus_gpa: float
    working_travel_mm: float
    total_force_gf: float
    total_force_kgf: float
    total_force_n: float
    ei_fr4_n_mm2: float
    ei_stiffener_n_mm2: float
    ei_composite_n_mm2: float
    stiffening_factor: float
    unbacked_fr4_bow_mm: float
    unbacked_travel_loss_pct: float
    unbacked_risk_level: str
    stiffened_bow_mm: float
    stiffened_travel_loss_pct: float
    remaining_center_travel_mm: float
    risk_level: str
    recommended_min_stiffener_mm: float
    diagnostic_advice: str
    dfm_checklist: tuple[str, ...]
    warnings: tuple[str, ...]


def _classify_stroke_risk(bow_mm: float, travel_loss_pct: float) -> str:
    """Classify center-vs-perimeter probe stroke loss risk."""
    if travel_loss_pct >= 25.0 or bow_mm >= 0.10:
        return "HIGH_OPEN_RISK — ADD >=4mm SUS304 BACKING STIFFENER"
    if travel_loss_pct >= 10.0 or bow_mm >= 0.04:
        return "MARGINAL"
    return "PASS"


def _patch_bending_deflection_mm(force_n: float, span_mm: float, ei_n_mm2: float) -> float:
    """Roark Table 8.1 (fixed-fixed span at mounting screws, central socket array patch a = 0.56*L).

    delta_max = F * (2*L^3 - 2*L*a^2 + a^3) / (384 * E * I)
    """
    a_mm = ACTIVE_ARRAY_SPAN_RATIO * span_mm
    geom_num = (2.0 * (span_mm ** 3)) - (2.0 * span_mm * (a_mm ** 2)) + (a_mm ** 3)
    return (force_n * geom_num) / (384.0 * ei_n_mm2)


def evaluate_bga_stiffener_bow(
    *,
    pin_count: int = 620,
    force_gf_per_pin: float = 28.0,
    span_mm: float = 48.0,
    pcb_thickness_mm: float = 1.6,
    pcb_width_mm: float = 54.0,
    pcb_modulus_gpa: float = 18.0,
    stiffener_thickness_mm: float = 4.0,
    stiffener_modulus_gpa: float = 193.0,
    working_travel_mm: float = 0.45,
) -> BgaStiffenerBowResult:
    """Compute unbacked vs. stiffened BGA load-board bow and probe travel-loss risk."""
    if isinstance(pin_count, bool) or not isinstance(pin_count, int) or not 4 <= pin_count <= 25000:
        raise ValueError("pin_count must be an integer between 4 and 25000")
    if not 3.0 <= force_gf_per_pin <= 300.0:
        raise ValueError("force_gf_per_pin must be between 3.0 and 300.0 gf")
    if not 8.0 <= span_mm <= 250.0:
        raise ValueError("span_mm must be between 8.0 and 250.0 mm")
    if not 0.6 <= pcb_thickness_mm <= 10.0:
        raise ValueError("pcb_thickness_mm must be between 0.6 and 10.0 mm")
    if not 8.0 <= pcb_width_mm <= 300.0:
        raise ValueError("pcb_width_mm must be between 8.0 and 300.0 mm")
    if not 2.0 <= pcb_modulus_gpa <= 80.0:
        raise ValueError("pcb_modulus_gpa must be between 2.0 and 80.0 GPa")
    if not 0.0 <= stiffener_thickness_mm <= 25.0:
        raise ValueError("stiffener_thickness_mm must be between 0.0 and 25.0 mm")
    if not 10.0 <= stiffener_modulus_gpa <= 450.0:
        raise ValueError("stiffener_modulus_gpa must be between 10.0 and 450.0 GPa")
    if not 0.05 <= working_travel_mm <= 5.0:
        raise ValueError("working_travel_mm must be between 0.05 and 5.0 mm")

    total_gf = round(pin_count * force_gf_per_pin, 1)
    total_kgf = round(total_gf / 1000.0, 2)
    total_n = round((total_gf / 1000.0) * 9.80665, 2)

    # Convert GPa -> MPa (N/mm^2)
    e_pcb_mpa = pcb_modulus_gpa * 1000.0
    e_stiff_mpa = stiffener_modulus_gpa * 1000.0

    i_pcb_mm4 = (pcb_width_mm * (pcb_thickness_mm ** 3)) / 12.0
    i_stiff_mm4 = (pcb_width_mm * (stiffener_thickness_mm ** 3)) / 12.0

    ei_fr4 = e_pcb_mpa * i_pcb_mm4
    ei_stiff = e_stiff_mpa * i_stiff_mm4
    # Unbonded slip-interface stack (PCB + insulating Mylar spacer + steel plate)
    ei_comp = ei_fr4 + ei_stiff
    stiff_factor = ei_comp / ei_fr4

    delta_fr4 = _patch_bending_deflection_mm(total_n, span_mm, ei_fr4)
    loss_fr4_pct = (delta_fr4 / working_travel_mm) * 100.0
    unbacked_risk = _classify_stroke_risk(delta_fr4, loss_fr4_pct)

    delta_stiff = _patch_bending_deflection_mm(total_n, span_mm, ei_comp)
    loss_stiff_pct = (delta_stiff / working_travel_mm) * 100.0
    active_risk = _classify_stroke_risk(delta_stiff, loss_stiff_pct)
    rem_travel = max(0.0, working_travel_mm - delta_stiff)

    # Minimum recommended stiffener plate thickness for PASS (<10% travel loss and <0.04 mm bow)
    if unbacked_risk == "PASS":
        rec_min_mm = 0.0
    else:
        target_bow_mm = min(0.095 * working_travel_mm, 0.038)
        ei_req = ei_fr4 * (delta_fr4 / max(target_bow_mm, 1e-6))
        ei_stiff_req = max(0.0, ei_req - ei_fr4)
        h_raw = ((12.0 * ei_stiff_req) / (e_stiff_mpa * pcb_width_mm)) ** (1.0 / 3.0)
        # Enforce >=4.0 mm minimum thread engagement when total preload >= 12 kgf
        if total_kgf >= 12.0:
            h_raw = max(h_raw, 4.0)
        rec_min_mm = next((g for g in STANDARD_PLATE_GAUGES_MM if g >= h_raw - 1e-9), math.ceil(h_raw))

    warnings: list[str] = []
    if stiffener_thickness_mm == 0.0 and unbacked_risk != "PASS":
        warnings.append(
            f"Unbacked {pcb_thickness_mm:g} mm FR4 deflects {delta_fr4:.4f} mm ({loss_fr4_pct:.1f}% of {working_travel_mm:g} mm probe working travel), "
            "unloading center BGA balls while perimeter balls over-compress."
        )
    if 0.0 < stiffener_thickness_mm < 4.0 and total_kgf >= 12.0:
        warnings.append(
            f"Stiffener thickness ({stiffener_thickness_mm:g} mm) provides shallow M3/M4 thread engagement under {total_kgf:.2f} kgf preload; "
            "use >= 4.0 mm SUS304 plate to prevent thread stripping."
        )
    if active_risk != "PASS":
        warnings.append(
            f"Evaluated stack still loses {loss_stiff_pct:.1f}% of rated working travel ({delta_stiff:.4f} mm bow); "
            f"upgrade to >= {max(rec_min_mm, 4.0):g} mm SUS304 backing stiffener or shorten screw span."
        )
    if total_kgf >= 15.0:
        warnings.append(
            f"High clamp force ({total_kgf:.2f} kgf / {total_n:.1f} N): specify a rotary torque-knob or cam-lever lid with a self-leveling floating pressure plate."
        )

    if active_risk == "PASS":
        if stiffener_thickness_mm > 0.0:
            advice = (
                f"PASS: {stiffener_thickness_mm:g} mm backing stiffener boosts flexural rigidity {stiff_factor:.1f}x, "
                f"cutting center PCB bow from {delta_fr4:.4f} mm ({loss_fr4_pct:.1f}% stroke loss) down to "
                f"{delta_stiff:.4f} mm ({loss_stiff_pct:.2f}% stroke loss). Include a 0.5-1.0 mm insulating Mylar/FR4 sheet."
            )
        else:
            advice = (
                f"PASS: Unbacked {pcb_thickness_mm:g} mm PCB bow is {delta_fr4:.4f} mm ({loss_fr4_pct:.1f}% of working travel), "
                "within safe uniform-preload margin without an underside stiffener."
            )
    elif active_risk == "MARGINAL":
        advice = (
            f"MARGINAL: Center bow of {delta_stiff:.4f} mm consumes {loss_stiff_pct:.1f}% of probe working travel. "
            f"Add or thicken underside SUS304 backing stiffener to >= {max(rec_min_mm, 4.0):g} mm with insulating spacer."
        )
    else:
        advice = (
            f"HIGH_OPEN_RISK: Center PCB bow ({delta_stiff:.4f} mm) consumes {loss_stiff_pct:.1f}% of the {working_travel_mm:g} mm probe working stroke, "
            f"creating intermittent center-array open circuits. Add >= {max(rec_min_mm, 4.0):g} mm SUS304 backing stiffener."
        )

    checklist = (
        f"Reserve backside SMD component keep-out across >= {pcb_width_mm:g} x {span_mm + 10.0:g} mm under the socket footprint (or machine relief pockets in the stiffener)",
        "Place 4x NPTH mounting holes + 2x asymmetric alignment dowel holes referenced directly to BGA ball A1 / array center datum",
        "Insert a 0.5-1.0 mm die-cut Mylar or FR4 insulating spacer between PCB bottom solder mask and the SUS304 stiffener plate",
        f"Verify total probe stack-up budget: package coplanarity + thermal warpage + stiffened PCB bow ({delta_stiff:.4f} mm) <= 80% of {working_travel_mm:g} mm working travel",
        "For >= 0.80 mm vs. <= 0.50 mm pitch 3-plate guide assemblies, match CNC PEEK 450G guide-plate thickness to prevent probe barrel binding",
    )

    return BgaStiffenerBowResult(
        pin_count=pin_count,
        force_gf_per_pin=round(force_gf_per_pin, 2),
        span_mm=round(span_mm, 2),
        pcb_thickness_mm=round(pcb_thickness_mm, 2),
        pcb_width_mm=round(pcb_width_mm, 2),
        pcb_modulus_gpa=round(pcb_modulus_gpa, 2),
        stiffener_thickness_mm=round(stiffener_thickness_mm, 2),
        stiffener_modulus_gpa=round(stiffener_modulus_gpa, 2),
        working_travel_mm=round(working_travel_mm, 3),
        total_force_gf=total_gf,
        total_force_kgf=total_kgf,
        total_force_n=total_n,
        ei_fr4_n_mm2=round(ei_fr4, 1),
        ei_stiffener_n_mm2=round(ei_stiff, 1),
        ei_composite_n_mm2=round(ei_comp, 1),
        stiffening_factor=round(stiff_factor, 2),
        unbacked_fr4_bow_mm=round(delta_fr4, 4),
        unbacked_travel_loss_pct=round(loss_fr4_pct, 2),
        unbacked_risk_level=unbacked_risk,
        stiffened_bow_mm=round(delta_stiff, 4),
        stiffened_travel_loss_pct=round(loss_stiff_pct, 2),
        remaining_center_travel_mm=round(rem_travel, 4),
        risk_level=active_risk,
        recommended_min_stiffener_mm=rec_min_mm,
        diagnostic_advice=advice,
        dfm_checklist=checklist,
        warnings=tuple(warnings),
    )


def _format_human(res: BgaStiffenerBowResult) -> str:
    lines = [
        "=== Large-BGA / FCBGA Load-Board Bow & SUS304 Backing-Stiffener Checker ===",
        f"Array & Probe Load   : {res.pin_count} pins @ {res.force_gf_per_pin:g} gf/pin -> {res.total_force_kgf:.2f} kgf ({res.total_force_n:.2f} N)",
        f"Bolt Span & Width    : {res.span_mm:g} mm screw span | {res.pcb_width_mm:g} mm effective load width",
        f"PCB Stack            : {res.pcb_thickness_mm:g} mm FR4 (E = {res.pcb_modulus_gpa:g} GPa, EI = {res.ei_fr4_n_mm2:,.1f} N*mm^2)",
        f"Backing Stiffener    : {res.stiffener_thickness_mm:g} mm plate (E = {res.stiffener_modulus_gpa:g} GPa, EI_eq = {res.ei_composite_n_mm2:,.1f} N*mm^2)",
        f"Probe Working Travel : {res.working_travel_mm:.3f} mm rated stroke",
        "-" * 75,
        f"Unbacked Bare FR4    : {res.unbacked_fr4_bow_mm:.4f} mm bow ({res.unbacked_travel_loss_pct:.2f}% stroke loss) -> [{res.unbacked_risk_level}]",
        f"Evaluated Stack Bow  : {res.stiffened_bow_mm:.4f} mm bow ({res.stiffened_travel_loss_pct:.2f}% stroke loss, {res.remaining_center_travel_mm:.4f} mm center stroke left)",
        f"Stiffening Factor    : {res.stiffening_factor:.2f}x rigidity gain | Min Recommended SUS304 Plate: {res.recommended_min_stiffener_mm:g} mm",
        f"Stroke-Loss Verdict  : {res.risk_level}",
        f"Engineering Summary  : {res.diagnostic_advice}",
    ]
    if res.warnings:
        lines.append("\nDiagnostic Warnings:")
        for w in res.warnings:
            lines.append(f"  ! {w}")
    lines.append("\nBGA Backing-Stiffener & 3-Plate Guide DFM Checklist:")
    for idx, item in enumerate(res.dfm_checklist, 1):
        lines.append(f"  {idx}. {item}")
    lines.append(
        "\nReference Engineering Guides & 54-Package CAD Footprints:\n"
        "  - https://fasticsocket.com/guides/bga-three-plate-peek-vs-fr4-guide-plate-design\n"
        "  - https://fasticsocket.com/specs#warpage-travel-calculator\n"
        "  - https://fasticsocket.com/cases\n"
        "  - https://fasticsocket.com/footprints"
    )
    return "\n".join(lines)


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="bga-stiffener-bow-calc",
        description="Evaluate large-BGA/FCBGA test-board flexural bow, probe travel loss, and SUS304 backing-stiffener rigidity.",
    )
    p.add_argument("--pin-count", type=int, default=620, help="Active spring-probe count (default: 620)")
    p.add_argument("--force-gf-per-pin", type=float, default=28.0, help="Spring force per probe at working travel in gf (default: 28.0)")
    p.add_argument("--span-mm", type=float, default=48.0, help="Mounting screw center-to-center span in mm (default: 48.0)")
    p.add_argument("--pcb-thickness-mm", type=float, default=1.6, help="Load-board PCB thickness in mm (default: 1.6)")
    p.add_argument("--pcb-width-mm", type=float, default=54.0, help="Effective load-bearing strip width in mm (default: 54.0)")
    p.add_argument("--pcb-modulus-gpa", type=float, default=18.0, help="FR4 equivalent flexural modulus in GPa (default: 18.0)")
    p.add_argument(
        "--stiffener-thickness-mm",
        type=float,
        default=4.0,
        help="Underside backing-stiffener thickness in mm; set 0 for unbacked bare PCB (default: 4.0)",
    )
    p.add_argument("--stiffener-modulus-gpa", type=float, default=193.0, help="Backing-stiffener elastic modulus in GPa (default: 193.0 for SUS304)")
    p.add_argument("--working-travel-mm", type=float, default=0.45, help="Spring-probe rated working travel in mm (default: 0.45)")
    p.add_argument("--json", action="store_true", help="Emit structured JSON output")
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        res = evaluate_bga_stiffener_bow(
            pin_count=args.pin_count,
            force_gf_per_pin=args.force_gf_per_pin,
            span_mm=args.span_mm,
            pcb_thickness_mm=args.pcb_thickness_mm,
            pcb_width_mm=args.pcb_width_mm,
            pcb_modulus_gpa=args.pcb_modulus_gpa,
            stiffener_thickness_mm=args.stiffener_thickness_mm,
            stiffener_modulus_gpa=args.stiffener_modulus_gpa,
            working_travel_mm=args.working_travel_mm,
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

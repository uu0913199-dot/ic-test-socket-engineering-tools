#!/usr/bin/env python3
"""Burn-In & HTOL Test Socket Housing Polymer & Spring-Alloy Selector.

Zero-dependency engineering helper to pre-screen housing polymers
(PEEK 450G, Torlon 4203/5030 PAI, PEI/Ultem, or ambient bench polymers),
spring-probe metallurgy, and Burn-In Board (BIB) RFQ inputs across chamber
temperature, pitch, pin count, dwell duration, and HAST/THB humidity conditions.
"""
from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict, dataclass


@dataclass(frozen=True)
class BurnInSelectionResult:
    """Indicative engineering selection summary for burn-in / HTOL sockets."""

    temp_c: float
    pitch_mm: float
    pins: int
    hours: int
    force_per_pin_gf: float
    hast_humidity: bool
    total_force_kgf: float
    total_force_n: float
    socket_class: str
    primary_polymer: str
    alternate_polymer: str
    spring_metallurgy: str
    bib_actuation_note: str
    rfq_checklist: tuple[str, ...]
    warnings: tuple[str, ...]


def select_burnin_polymer(
    *,
    temp_c: float,
    pitch_mm: float,
    pins: int = 64,
    hours: int = 1000,
    force_per_pin_gf: float = 30.0,
    hast_humidity: bool = False,
) -> BurnInSelectionResult:
    """Return preliminary housing polymer, spring-probe, and BIB review guidance."""
    if isinstance(pins, bool) or not isinstance(pins, int) or not 1 <= pins <= 5000:
        raise ValueError("pins must be an integer between 1 and 5000")
    if isinstance(hours, bool) or not isinstance(hours, int) or not 1 <= hours <= 20000:
        raise ValueError("hours must be an integer between 1 and 20000")
    if not -65.0 <= temp_c <= 260.0:
        raise ValueError("temp_c must be between -65 and 260 °C")
    if not 0.30 <= pitch_mm <= 5.45:
        raise ValueError("pitch_mm must be between 0.30 and 5.45 mm")
    if not 5.0 <= force_per_pin_gf <= 200.0:
        raise ValueError("force_per_pin_gf must be between 5.0 and 200.0 gf")

    total_kgf = round((pins * force_per_pin_gf) / 1000.0, 2)
    total_n = round(total_kgf * 9.80665, 1)

    warnings: list[str] = []

    # Determine socket class & housing polymer
    if temp_c <= 55.0 and not hast_humidity and hours <= 200:
        socket_class = "Room-Temperature Bench / Programming Socket"
        if pitch_mm >= 0.65 and total_kgf < 5.0:
            primary = "ESD-Safe 3D-Printed Polymer (>= 0.65 mm pitch) or CNC PEEK 450G"
            alternate = "CNC PEEK 450G for extended cycle life"
        else:
            primary = "CNC PEEK 450G"
            alternate = "Torlon 4203 / 5030 (PAI) for high total clamp loads"
    elif (
        temp_c <= 135.0
        and pitch_mm >= 0.65
        and total_kgf < 8.0
        and not hast_humidity
    ):
        socket_class = "Moderate-Pitch Chamber Burn-In Socket"
        primary = "PEI (Ultem grades) or PEEK 450G"
        alternate = "PEEK 450G for tighter drill tolerances or multi-cycle cleaning"
    elif (
        temp_c <= 155.0
        and total_kgf < 12.0
        and (pitch_mm < 0.65 or hast_humidity or temp_c > 135.0)
    ):
        socket_class = "Fine-Pitch HTOL / HAST Chamber Socket"
        primary = "PEEK 450G (unfilled / ceramic-filled)"
        alternate = "Torlon 4203 / 5030 (PAI) if clamp force or stiffness margin increases"
    else:
        socket_class = "High-Temperature / High-Load HTOL Chamber Socket"
        primary = "Torlon 4203 / 5030 (PAI)"
        alternate = "Ceramic-filled PEEK 450G (verify wall thickness and creep margin)"

    if hast_humidity:
        if "Torlon" in primary:
            warnings.append(
                "HAST / THB humid stress flagged with high temp/load: verify moisture absorption and post-bake stability of PAI (Torlon) vs. PEEK 450G against your exact chamber %RH and pressure profile."
            )
        else:
            warnings.append(
                "HAST / THB humid stress flagged: PEEK 450G is favored for low moisture uptake; confirm corrosion-resistant probe plating and BIB pad finish."
            )

    if pitch_mm <= 0.50:
        warnings.append(
            f"Fine pitch ({pitch_mm:g} mm) leaves thin inter-hole guide walls (hundreds of microns): require burr-free CNC-drilled PEEK or Torlon guide plates rather than 3D-printed bodies."
        )

    if temp_c > 180.0:
        warnings.append(
            f"Elevated chamber temperature ({temp_c:g} °C > 180 °C): confirm exact polymer glass-transition/creep limits and specialty high-temperature spring alloy datasheet before tooling."
        )

    # Spring probe metallurgy
    if temp_c >= 125.0 or (temp_c >= 100.0 and hours >= 500) or hast_humidity:
        spring = (
            "High-temperature BeCu or high-stability chamber spring alloy with precious-metal-plated plungers "
            "(avoid standard music-wire springs that lose preload via stress relaxation at +150 °C / 1,000 h)."
        )
    else:
        spring = "Standard ambient BeCu / music-wire spring probes matched to IC pad, ball, or lead finish."

    # BIB & actuation note
    if total_kgf >= 15.0:
        bib_note = (
            f"Total preload ~{total_kgf:.2f} kgf ({total_n:.1f} N): use floating pressure plate / screw-down or cam latch "
            "with an underside metal backing stiffener on the burn-in board (BIB) to prevent PCB bow."
        )
    elif total_kgf >= 5.0:
        bib_note = (
            f"Total preload ~{total_kgf:.2f} kgf ({total_n:.1f} N): check BIB thickness and adjacent site-to-site spacing; "
            "consider compact narrow-latch clamshell or open-top actuation for multi-site oven airflow."
        )
    else:
        bib_note = (
            f"Total preload ~{total_kgf:.2f} kgf ({total_n:.1f} N): suited to compact open-top or narrow-latch clamshell "
            "arrays across dense multi-site burn-in boards (BIB)."
        )

    rfq_checklist = (
        "1. Device P/N, dimensioned POD PDF, ball/pin map, and Pin-1 / A1 orientation",
        f"2. Chamber temperature profile ({temp_c:g} °C), dwell duration ({hours} h)"
        + (", and HAST/THB %RH profile" if hast_humidity else ""),
        "3. Electrical bias voltage, continuous/pulsed current per contact, and duty cycle",
        "4. Burn-in board (BIB) hole pattern, site-to-site pitch, and chamber Z-height clearance",
        "5. Exposed thermal/ground center-pad connection requirement (GND, isolated, or N/C)",
        "6. Test site count, socket quantity per board, and target dispatch schedule",
    )

    return BurnInSelectionResult(
        temp_c=temp_c,
        pitch_mm=pitch_mm,
        pins=pins,
        hours=hours,
        force_per_pin_gf=force_per_pin_gf,
        hast_humidity=hast_humidity,
        total_force_kgf=total_kgf,
        total_force_n=total_n,
        socket_class=socket_class,
        primary_polymer=primary,
        alternate_polymer=alternate,
        spring_metallurgy=spring,
        bib_actuation_note=bib_note,
        rfq_checklist=rfq_checklist,
        warnings=tuple(warnings),
    )


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Select preliminary Burn-In / HTOL test socket housing polymers (PEEK 450G, Torlon PAI, Ultem PEI) and spring metallurgy.",
    )
    parser.add_argument("--temp-c", type=float, required=True, help="Max chamber temperature in °C (-65..260)")
    parser.add_argument("--pitch-mm", type=float, required=True, help="Minimum terminal/ball pitch in mm (0.30..5.45)")
    parser.add_argument("--pins", type=int, default=64, help="Active contact count (default: 64)")
    parser.add_argument("--hours", type=int, default=1000, help="Dwell duration at temperature in hours (default: 1000)")
    parser.add_argument("--force-gf", type=float, default=30.0, help="Nominal spring force per pin in gf (default: 30.0)")
    parser.add_argument("--hast", action="store_true", help="Include HAST / THB humid stress screening notes")
    parser.add_argument("--json", action="store_true", help="Print structured JSON output")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)
    try:
        res = select_burnin_polymer(
            temp_c=args.temp_c,
            pitch_mm=args.pitch_mm,
            pins=args.pins,
            hours=args.hours,
            force_per_pin_gf=args.force_gf,
            hast_humidity=args.hast,
        )
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2

    if args.json:
        print(json.dumps(asdict(res), indent=2))
        return 0

    lines = [
        "Burn-In & HTOL Socket Polymer Selection (Indicative)",
        "-" * 54,
        f"Inputs      : {res.temp_c:g} °C | {res.hours} h | pitch {res.pitch_mm:g} mm | {res.pins} pins @ {res.force_per_pin_gf:g} gf"
        + (" | HAST/THB" if res.hast_humidity else ""),
        f"Total Force : {res.total_force_kgf:.2f} kgf ({res.total_force_n:.1f} N)",
        f"Class       : {res.socket_class}",
        f"Primary     : {res.primary_polymer}",
        f"Alternate   : {res.alternate_polymer}",
        f"Probes      : {res.spring_metallurgy}",
        f"BIB / Lid   : {res.bib_actuation_note}",
        "RFQ Inputs  :",
    ]
    lines.extend(f"  {item}" for item in res.rfq_checklist)
    if res.warnings:
        lines.append("Warnings    :")
        lines.extend(f"  - {w}" for w in res.warnings)
    lines.append("Guides      : https://fasticsocket.com/products/burn-in-test-sockets")
    lines.append("              https://fasticsocket.com/guides/htol-burn-in-socket-materials-peek-torlon")
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

#!/usr/bin/env python3
"""IC Test Socket Spring-Probe Actuation Force & Construction Estimator.

Zero-dependency engineering helper for sizing total pogo-pin spring load,
actuation mechanism class, PCB backing-plate requirements, and indicative
housing construction review paths (3D-printed vs. CNC PEEK/Torlon).
"""
from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict, dataclass

GF_TO_NEWTON = 0.00980665


@dataclass(frozen=True)
class SocketForceEstimate:
    """Structured engineering estimate for a spring-probe IC test socket."""

    pins: int
    force_per_pin_gf: float
    pitch_mm: float
    temp_c: float
    total_force_gf: float
    total_force_kgf: float
    total_force_n: float
    recommended_actuation: str
    backing_plate_note: str
    construction_review: str
    warnings: tuple[str, ...]


def estimate_socket_force(
    *,
    pins: int,
    force_per_pin_gf: float = 30.0,
    pitch_mm: float = 0.8,
    temp_c: float = 25.0,
) -> SocketForceEstimate:
    """Calculate total probe clamping load and indicative fixture review notes."""
    if isinstance(pins, bool) or not isinstance(pins, int) or not 1 <= pins <= 20000:
        raise ValueError("pins must be an integer between 1 and 20000")
    if not 1.0 <= force_per_pin_gf <= 500.0:
        raise ValueError("force_per_pin_gf must be between 1.0 and 500.0 gf")
    if not 0.1 <= pitch_mm <= 10.0:
        raise ValueError("pitch_mm must be between 0.1 and 10.0 mm")
    if not -65.0 <= temp_c <= 250.0:
        raise ValueError("temp_c must be between -65.0 and 250.0 C")

    total_gf = round(pins * force_per_pin_gf, 2)
    total_kgf = round(total_gf / 1000.0, 3)
    total_n = round(total_gf * GF_TO_NEWTON, 2)

    if total_kgf < 2.0:
        actuation = "Hand clip, simple hinged latch, or open-top manual press"
    elif total_kgf < 10.0:
        actuation = "Balanced clamshell latch or parallel compression lid"
    else:
        actuation = "Rotary screw-down or multi-point compression lid with floating pressure plate"

    if total_kgf >= 15.0:
        backing = "Strongly recommended: rigid bottom backing/stiffener plate to prevent PCB bowing and corner opens."
    elif total_kgf >= 5.0:
        backing = "Recommended: verify PCB thickness, mounting boss spacing, and board support beneath socket."
    else:
        backing = "Standard PCB support is usually sufficient; confirm mounting clearance near socket outline."

    if temp_c > 70.0 or pitch_mm < 0.65:
        reasons = []
        if temp_c > 70.0:
            reasons.append(f"elevated temperature ({temp_c:.0f} C)")
        if pitch_mm < 0.65:
            reasons.append(f"fine pitch ({pitch_mm:.2f} mm < 0.65 mm)")
        construction = (
            "CNC-machined engineering plastic (e.g., PEEK or Torlon) guide plate and housing review "
            f"due to {' and '.join(reasons)}."
        )
    else:
        construction = (
            "Eligible for 3D-printed locating nest/housing first review (room-temperature fixture, "
            f"pitch {pitch_mm:.2f} mm >= 0.65 mm) paired with metal spring probes."
        )

    warnings: list[str] = []
    if pitch_mm < 0.35:
        warnings.append("Pitch < 0.35 mm requires project-specific probe and alignment feasibility review.")
    if temp_c >= 150.0:
        warnings.append("Temperature >= 150 C requires Torlon/high-temp probe spring & chamber dwell review.")
    if total_kgf >= 30.0:
        warnings.append("Total load >= 30 kgf: check package warpage, die crack margin, and handler/bench ergonomics.")

    return SocketForceEstimate(
        pins=pins,
        force_per_pin_gf=force_per_pin_gf,
        pitch_mm=pitch_mm,
        temp_c=temp_c,
        total_force_gf=total_gf,
        total_force_kgf=total_kgf,
        total_force_n=total_n,
        recommended_actuation=actuation,
        backing_plate_note=backing,
        construction_review=construction,
        warnings=tuple(warnings),
    )


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Estimate IC test socket spring-probe actuation force and construction review notes.",
    )
    parser.add_argument("--pins", type=int, required=True, help="Active spring-probe / pin count (1..20000)")
    parser.add_argument("--force-gf", type=float, default=30.0, help="Working force per pin in gf (default: 30.0)")
    parser.add_argument("--pitch-mm", type=float, default=0.8, help="Minimum terminal pitch in mm (default: 0.8)")
    parser.add_argument("--temp-c", type=float, default=25.0, help="Target test temperature in C (default: 25.0)")
    parser.add_argument("--json", action="store_true", help="Print structured JSON output")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)
    try:
        est = estimate_socket_force(
            pins=args.pins,
            force_per_pin_gf=args.force_gf,
            pitch_mm=args.pitch_mm,
            temp_c=args.temp_c,
        )
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2

    if args.json:
        print(json.dumps(asdict(est), indent=2))
        return 0

    lines = [
        "IC Test Socket Actuation Force Estimate (Indicative)",
        "-" * 52,
        f"Inputs            : {est.pins} pins @ {est.force_per_pin_gf:.1f} gf/pin | pitch {est.pitch_mm:.2f} mm | {est.temp_c:.1f} C",
        f"Total Spring Load : {est.total_force_gf:.1f} gf | {est.total_force_kgf:.3f} kgf | {est.total_force_n:.2f} N",
        f"Lid Actuation     : {est.recommended_actuation}",
        f"PCB Support       : {est.backing_plate_note}",
        f"Housing Review    : {est.construction_review}",
    ]
    if est.warnings:
        lines.append("Review Flags      :")
        lines.extend(f"  - {item}" for item in est.warnings)
    lines.append("Interactive tool  : https://fasticsocket.com/specs#force-estimator")
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

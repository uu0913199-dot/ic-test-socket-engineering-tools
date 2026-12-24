#!/usr/bin/env python3
"""SOIC / SOP / TSSOP / SSOP Gull-Wing Socket Cavity Matcher.

Zero-dependency engineering helper to distinguish common gull-wing IC package
widths (150 mil, 208 mil, 300 mil) and fine-pitch variants (TSSOP / SSOP / QSOP)
so engineers do not order a test or programming socket by pin count alone.
"""
from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict, dataclass


@dataclass(frozen=True)
class GullWingFamily:
    code: str
    pitch_mm: float
    body_nominal_mm: float
    body_min_mm: float
    body_max_mm: float
    span_nominal_mm: float
    span_min_mm: float
    span_max_mm: float
    common_pins: tuple[int, ...]
    typical_devices: str


FAMILIES: tuple[GullWingFamily, ...] = (
    GullWingFamily(
        code="SOIC-N (150 mil)",
        pitch_mm=1.27,
        body_nominal_mm=3.9,
        body_min_mm=3.7,
        body_max_mm=4.1,
        span_nominal_mm=6.0,
        span_min_mm=5.7,
        span_max_mm=6.3,
        common_pins=(8, 14, 16),
        typical_devices="Logic, EEPROM, op-amps",
    ),
    GullWingFamily(
        code="SOIC-W / EIAJ (208 mil)",
        pitch_mm=1.27,
        body_nominal_mm=5.3,
        body_min_mm=5.0,
        body_max_mm=5.6,
        span_nominal_mm=8.0,
        span_min_mm=7.6,
        span_max_mm=8.4,
        common_pins=(8, 14, 16),
        typical_devices="SPI NOR Flash, wide-body 8-pin MCUs (e.g., 208 mil SOP-8)",
    ),
    GullWingFamily(
        code="SOIC-WB (300 mil)",
        pitch_mm=1.27,
        body_nominal_mm=7.5,
        body_min_mm=7.2,
        body_max_mm=7.8,
        span_nominal_mm=10.3,
        span_min_mm=9.9,
        span_max_mm=10.7,
        common_pins=(14, 16, 18, 20, 24, 28),
        typical_devices="Isolated gate drivers, transceivers, wide logic",
    ),
    GullWingFamily(
        code="TSSOP (4.4 mm body)",
        pitch_mm=0.65,
        body_nominal_mm=4.4,
        body_min_mm=4.2,
        body_max_mm=4.6,
        span_nominal_mm=6.4,
        span_min_mm=6.1,
        span_max_mm=6.7,
        common_pins=(8, 14, 16, 20, 24, 28),
        typical_devices="MCUs, sensors, analog/mixed-signal",
    ),
    GullWingFamily(
        code="MSOP / SSOP (3.0 mm body)",
        pitch_mm=0.65,
        body_nominal_mm=3.0,
        body_min_mm=2.8,
        body_max_mm=3.2,
        span_nominal_mm=4.9,
        span_min_mm=4.6,
        span_max_mm=5.2,
        common_pins=(8, 10),
        typical_devices="Compact analog, regulators, ADCs",
    ),
    GullWingFamily(
        code="QSOP / SSOP-150mil",
        pitch_mm=0.635,
        body_nominal_mm=3.9,
        body_min_mm=3.7,
        body_max_mm=4.1,
        span_nominal_mm=6.0,
        span_min_mm=5.7,
        span_max_mm=6.3,
        common_pins=(16, 20, 24, 28),
        typical_devices="Multiplexers, bus switches, compact logic",
    ),
)


@dataclass(frozen=True)
class CavityMatchResult:
    """Structured result for gull-wing test/programming socket cavity matching."""

    pins: int
    pitch_mm: float
    body_width_mm: float | None
    lead_span_mm: float | None
    exposed_pad: bool
    matched_family: str | None
    candidate_families: tuple[str, ...]
    interchangeability_note: str
    checks: tuple[str, ...]
    warnings: tuple[str, ...]


def match_gull_wing_cavity(
    *,
    pins: int,
    pitch_mm: float,
    body_width_mm: float | None = None,
    lead_span_mm: float | None = None,
    exposed_pad: bool = False,
) -> CavityMatchResult:
    """Match gull-wing package dimensions to standard SOIC/SOP/TSSOP/SSOP cavities."""
    if isinstance(pins, bool) or not isinstance(pins, int) or not 4 <= pins <= 64 or pins % 2 != 0:
        raise ValueError("pins must be an even integer between 4 and 64")
    if not 0.3 <= pitch_mm <= 2.54:
        raise ValueError("pitch_mm must be between 0.3 and 2.54 mm")
    if body_width_mm is not None and not 1.5 <= body_width_mm <= 15.0:
        raise ValueError("body_width_mm must be between 1.5 and 15.0 mm")
    if lead_span_mm is not None and not 2.5 <= lead_span_mm <= 20.0:
        raise ValueError("lead_span_mm must be between 2.5 and 20.0 mm")

    pitch_matches = [f for f in FAMILIES if abs(f.pitch_mm - pitch_mm) <= 0.04]
    # Also allow 0.50 mm MSOP-10 note when user inputs 0.5 mm + ~3.0 mm body
    candidates = list(pitch_matches)
    if body_width_mm is not None:
        candidates = [f for f in candidates if f.body_min_mm <= body_width_mm <= f.body_max_mm]
    if lead_span_mm is not None:
        candidates = [f for f in candidates if f.span_min_mm <= lead_span_mm <= f.span_max_mm]

    warnings: list[str] = []
    checks: list[str] = [
        "Confirm molded plastic body width (excluding leads), tip-to-tip lead span, and seating plane against the released POD PDF."
    ]

    if body_width_mm is None:
        warnings.append(
            f"Body width not provided: pin count ({pins}) and pitch ({pitch_mm:.2f} mm) alone cannot uniquely select a cavity "
            "(for example, 8-pin 1.27 mm parts exist in both 150 mil ~3.9 mm and 208 mil ~5.3 mm bodies)."
        )
    if lead_span_mm is None:
        warnings.append(
            "Tip-to-tip lead span not provided: verify span against contact-land centerlines before machining or ordering."
        )
    if pitch_mm <= 0.65:
        checks.append(
            "Fine-pitch gull-wing (<= 0.65 mm): favor low-force vertical actuation with a floating presser to protect lead coplanarity."
        )
    if exposed_pad:
        checks.append(
            "Exposed underside thermal pad (HTSSOP / SOP-EP): verify whether the pad is GND, thermal-only, non-ground, or N/C before adding center probes."
        )
    if abs(pitch_mm - 0.50) <= 0.03 and not candidates:
        warnings.append(
            "0.50 mm dual-row gull-wing detected (e.g., MSOP-10 or fine TSSOP): use a dedicated custom cavity matched to the exact POD."
        )

    matched_family: str | None = candidates[0].code if len(candidates) == 1 else None
    if matched_family:
        f = candidates[0]
        note = (
            f"Matched {f.code}: nominal {f.body_nominal_mm:.1f} mm body, "
            f"{f.span_nominal_mm:.1f} mm lead span, {f.pitch_mm:g} mm pitch ({f.typical_devices}). "
            "Do not substitute a different body-width socket with the same pin count."
        )
        if pins not in f.common_pins:
            warnings.append(
                f"{pins}-pin variant is less common for {f.code} (typical: {f.common_pins}); confirm exact JEDEC/vendor drawing."
            )
    elif len(candidates) > 1:
        names = ", ".join(c.code for c in candidates)
        note = f"Multiple candidate families match ({names}); provide both body width and tip-to-tip lead span to disambiguate."
    else:
        note = (
            "No single standard SOIC/TSSOP/SSOP envelope matched all supplied dimensions. "
            "Share the package outline drawing (POD) PDF for custom pocket sizing."
        )

    return CavityMatchResult(
        pins=pins,
        pitch_mm=pitch_mm,
        body_width_mm=body_width_mm,
        lead_span_mm=lead_span_mm,
        exposed_pad=exposed_pad,
        matched_family=matched_family,
        candidate_families=tuple(c.code for c in candidates),
        interchangeability_note=note,
        checks=tuple(checks),
        warnings=tuple(warnings),
    )


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Match SOIC/SOP/TSSOP/SSOP gull-wing dimensions to avoid body-width socket mismatches.",
    )
    parser.add_argument("--pins", type=int, required=True, help="Total pin count (even integer, 4..64)")
    parser.add_argument("--pitch-mm", type=float, required=True, help="Lead pitch in mm (e.g., 1.27, 0.65, 0.635)")
    parser.add_argument("--body-mm", type=float, default=None, help="Plastic body width in mm (excluding leads)")
    parser.add_argument("--span-mm", type=float, default=None, help="Tip-to-tip lead span in mm")
    parser.add_argument("--exposed-pad", action="store_true", help="Package includes an underside exposed thermal pad")
    parser.add_argument("--json", action="store_true", help="Print structured JSON output")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)
    try:
        res = match_gull_wing_cavity(
            pins=args.pins,
            pitch_mm=args.pitch_mm,
            body_width_mm=args.body_mm,
            lead_span_mm=args.span_mm,
            exposed_pad=args.exposed_pad,
        )
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2

    if args.json:
        print(json.dumps(asdict(res), indent=2))
        return 0

    lines = [
        "SOIC / SOP / TSSOP Socket Cavity Match (Indicative)",
        "-" * 52,
        f"Inputs      : {res.pins} pins | pitch {res.pitch_mm:g} mm | body {res.body_width_mm if res.body_width_mm is not None else 'unspecified'} mm | span {res.lead_span_mm if res.lead_span_mm is not None else 'unspecified'} mm",
        f"Match       : {res.matched_family or ('Ambiguous' if res.candidate_families else 'Custom / POD review')}",
        f"Candidates  : {', '.join(res.candidate_families) if res.candidate_families else 'none'}",
        f"Guidance    : {res.interchangeability_note}",
        "Checks      :",
    ]
    lines.extend(f"  - {c}" for c in res.checks)
    if res.warnings:
        lines.append("Warnings    :")
        lines.extend(f"  - {w}" for w in res.warnings)
    lines.append("Reference   : https://fasticsocket.com/packages/soic-sop-tssop-test-sockets")
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

#!/usr/bin/env python3
"""Preliminary PCB Keep-Out & Custom IC Test Socket RFQ Checklist Builder.

Matches the sizing heuristics of https://fasticsocket.com/specs#rfq-pack-builder
for zero-dependency CLI and spreadsheet/CI workflows.
All dimensions and suggested product lines are indicative guidance only; final
mechanical keep-outs are confirmed per IC package outline drawing (POD).
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Dict, List

PACKAGE_FAMILIES = ("BGA", "QFN", "WLCSP", "TO_POWER", "QFP")
ENVIRONMENTS = ("room", "chamber", "power")


def build_keepout_and_rfq_pack(
    *,
    package: str = "BGA",
    pins: int = 256,
    body_x_mm: float = 17.0,
    body_y_mm: float = 17.0,
    pitch_mm: float = 0.80,
    env: str = "room",
    second_source: bool = False,
) -> Dict[str, object]:
    """Return preliminary PCB keep-out envelope, suggested product line, and RFQ checklist."""
    pkg = package.strip().upper()
    if pkg not in PACKAGE_FAMILIES:
        raise ValueError(f"package must be one of {PACKAGE_FAMILIES}")
    if not (2 <= pins <= 10000):
        raise ValueError("pins must be between 2 and 10000")
    if not (1.0 <= body_x_mm <= 120.0) or not (1.0 <= body_y_mm <= 120.0):
        raise ValueError("body dimensions must be between 1.0 and 120.0 mm")
    if not (0.20 <= pitch_mm <= 5.00):
        raise ValueError("pitch_mm must be between 0.20 and 5.00 mm")
    env_clean = env.strip().lower()
    if env_clean not in ENVIRONMENTS:
        raise ValueError(f"env must be one of {ENVIRONMENTS}")

    margin_mm = 16.0
    if env_clean == "chamber" or pins >= 400 or pitch_mm < 0.5:
        margin_mm = 20.0
    if env_clean == "power" or pkg == "TO_POWER":
        margin_mm = 22.0

    env_x_mm = round(body_x_mm + margin_mm, 1)
    env_y_mm = round(body_y_mm + margin_mm, 1)

    line = "CONTINUITY"
    if env_clean == "chamber":
        line = "BURN_IN"
    elif env_clean == "power" or pkg == "TO_POWER":
        line = "POWER"
    elif pins >= 400 or pitch_mm < 0.5 or pkg == "WLCSP":
        line = "AI_OPEN_SHORT"

    checklist: List[str] = [
        "Package outline drawing (POD) PDF with tolerances and seating height",
        (
            "Ball / bump map with netlist (power, ground, signal and unpopulated pins)"
            if pkg in ("BGA", "WLCSP")
            else "Pinout / terminal table and exposed thermal-pad requirements"
        ),
        (
            "Burn-in / HTOL temperature profile and target chamber / BIB dimensions"
            if env_clean == "chamber"
            else (
                "Peak test voltage, continuous/pulse current, duty cycle and Kelvin sense pins"
                if env_clean == "power"
                else "Room-temperature test purpose (programming vs. open/short) and fixture actuation preference"
            )
        ),
        (
            "Existing PCB footprint Gerber / DXF and mounting-hole coordinates for drop-in match"
            if second_source
            else "Target PCB stackup / keep-out constraints and mounting-hole spacing preference"
        ),
    ]

    note = (
        "Second-source build matches your existing PCB pad array and mounting-hole pattern on review."
        if second_source
        else f"Includes ~{int(margin_mm)} mm perimeter allowance for guide frame, M2/M3 mounting holes and lid clearance (confirmed per POD)."
    )

    rfq_url = (
        f"https://fasticsocket.com/?line={line}&package={pkg}"
        f"&pins={pins}&pitch={pitch_mm:g}&body_x={body_x_mm:g}&body_y={body_y_mm:g}#fast-quote"
    )

    return {
        "package": pkg,
        "pins": pins,
        "body_x_mm": round(body_x_mm, 2),
        "body_y_mm": round(body_y_mm, 2),
        "pitch_mm": round(pitch_mm, 2),
        "env": env_clean,
        "second_source": second_source,
        "perimeter_allowance_mm": margin_mm,
        "indicative_keepout_x_mm": env_x_mm,
        "indicative_keepout_y_mm": env_y_mm,
        "suggested_line": line,
        "note": note,
        "checklist": checklist,
        "prefilled_rfq_url": rfq_url,
    }


def format_text_report(pack: Dict[str, object]) -> str:
    """Format a human-readable RFQ brief matching the web checklist download."""
    items = pack["checklist"]
    assert isinstance(items, list)
    lines = [
        "Fast IC Socket — Preliminary Keep-Out & RFQ Brief",
        (
            f"Package: {pack['package']} | Pins/Balls: {pack['pins']} | "
            f"Body: {pack['body_x_mm']} x {pack['body_y_mm']} mm | Min Pitch: {pack['pitch_mm']} mm"
        ),
        (
            f"Environment: {pack['env']} | Suggested Line: {pack['suggested_line']} | "
            f"Second-Source Match: {'Yes' if pack['second_source'] else 'No'}"
        ),
        (
            f"Indicative Socket Envelope / PCB Keep-Out: "
            f"~{pack['indicative_keepout_x_mm']} x {pack['indicative_keepout_y_mm']} mm "
            "(preliminary guidance; confirm per package drawing)"
        ),
        f"Notes: {pack['note']}",
        "",
        "Recommended RFQ Files & Inputs:",
    ]
    for i, item in enumerate(items, 1):
        lines.append(f"{i}. {item}")
    lines += [
        "",
        f"Pre-filled RFQ link: {pack['prefilled_rfq_url']}",
    ]
    return "\n".join(lines)


def main(argv: List[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Preliminary PCB Keep-Out & Custom IC Test Socket RFQ Brief Builder"
    )
    parser.add_argument("--package", default="BGA", choices=PACKAGE_FAMILIES, help="IC package family")
    parser.add_argument("--pins", type=int, default=256, help="Total active/array pin or ball count")
    parser.add_argument("--body-x", type=float, default=17.0, help="Package body X dimension (mm)")
    parser.add_argument("--body-y", type=float, default=17.0, help="Package body Y dimension (mm)")
    parser.add_argument("--pitch-mm", type=float, default=0.80, help="Minimum pad/ball/lead pitch (mm)")
    parser.add_argument("--env", default="room", choices=ENVIRONMENTS, help="Target test environment")
    parser.add_argument("--second-source", action="store_true", help="Drop-in replacement for an existing PCB footprint")
    parser.add_argument("--json", action="store_true", help="Output JSON payload")
    parser.add_argument("--out", type=Path, default=None, help="Optional file path to write the generated brief")
    args = parser.parse_args(argv)

    pack = build_keepout_and_rfq_pack(
        package=args.package,
        pins=args.pins,
        body_x_mm=args.body_x,
        body_y_mm=args.body_y,
        pitch_mm=args.pitch_mm,
        env=args.env,
        second_source=args.second_source,
    )
    output = json.dumps(pack, indent=2) if args.json else format_text_report(pack)
    if args.out is not None:
        args.out.write_text(output + "\n", encoding="utf-8")
    print(output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))

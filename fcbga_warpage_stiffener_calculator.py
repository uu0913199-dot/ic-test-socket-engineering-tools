"""FCBGA / LGA Warpage, Spring-Probe Working Travel & PCB Backing-Stiffener Calculator.

Zero-dependency engineering CLI matching https://fasticsocket.com/specs#warpage-travel-calculator.
"""
from __future__ import annotations

import argparse
import json
from dataclasses import asdict, dataclass


@dataclass(frozen=True)
class WarpageCheckResult:
    pins: int
    body_mm: float
    pcb_thickness_mm: float
    force_per_pin_gf: float
    temp_c: float
    coplanarity_mm: float
    backing_plate: bool
    total_force_kgf: float
    total_force_n: float
    thermal_warpage_adder_mm: float
    estimated_pcb_bow_mm: float
    min_recommended_working_travel_mm: float
    stiffener_recommendation: str
    lid_recommendation: str


def evaluate_warpage_and_travel(
    pins: int = 1156,
    body_mm: float = 35.0,
    pcb_thickness_mm: float = 2.4,
    force_per_pin_gf: float = 25.0,
    temp_c: float = 125.0,
    coplanarity_mm: float = 0.15,
    backing_plate: bool = True,
) -> WarpageCheckResult:
    if pins < 4 or pins > 20000:
        raise ValueError("pins must be between 4 and 20000")
    if body_mm < 2.0 or body_mm > 120.0:
        raise ValueError("body_mm must be between 2.0 and 120.0")
    if pcb_thickness_mm < 0.8 or pcb_thickness_mm > 8.0:
        raise ValueError("pcb_thickness_mm must be between 0.8 and 8.0")
    if force_per_pin_gf < 5.0 or force_per_pin_gf > 150.0:
        raise ValueError("force_per_pin_gf must be between 5.0 and 150.0")

    total_kgf = round(pins * force_per_pin_gf / 1000.0, 2)
    total_n = round(total_kgf * 9.80665, 1)

    delta_t = max(0.0, temp_c - 25.0)
    thermal_warpage = round((body_mm / 35.0) * (delta_t / 100.0) * 0.08, 3)

    span = body_mm + 14.0
    unbacked_bow = (total_kgf / 20.0) * ((span / 50.0) ** 3) * ((2.4 / pcb_thickness_mm) ** 3) * 0.14
    pcb_bow = round(unbacked_bow * (0.18 if backing_plate else 1.0), 3)

    overdrive_guard = 0.10
    min_work_travel = round(coplanarity_mm + thermal_warpage + pcb_bow + overdrive_guard, 2)

    if total_kgf >= 12.0 or unbacked_bow >= 0.08:
        stiffener = (
            "Required: rigid anodized-aluminum or stainless steel underside backing stiffener plate with insulating Mylar/FR4 sheet"
            if backing_plate
            else "HIGH BOW RISK without backing plate: add rigid underside steel/aluminum backing stiffener or thicken load board >= 3.2 mm"
        )
    elif total_kgf >= 5.0:
        stiffener = "Recommended: evaluate underside backing plate on <= 1.6 mm FR4 boards to limit center pad deflection"
    else:
        stiffener = "Standard direct PCB screw mount typically sufficient on >= 1.6 mm FR4"

    if total_kgf >= 15.0 or body_mm >= 27.0:
        lid = "Rotary torque knob or cam-lever lid driving a self-leveling floating pressure plate"
    elif total_kgf >= 5.0:
        lid = "Reinforced metal-latch clamshell with central floating pressure plate"
    else:
        lid = "Standard clamshell or open-top vertical compression nest"

    return WarpageCheckResult(
        pins=pins,
        body_mm=body_mm,
        pcb_thickness_mm=pcb_thickness_mm,
        force_per_pin_gf=force_per_pin_gf,
        temp_c=temp_c,
        coplanarity_mm=coplanarity_mm,
        backing_plate=backing_plate,
        total_force_kgf=total_kgf,
        total_force_n=total_n,
        thermal_warpage_adder_mm=thermal_warpage,
        estimated_pcb_bow_mm=pcb_bow,
        min_recommended_working_travel_mm=min_work_travel,
        stiffener_recommendation=stiffener,
        lid_recommendation=lid,
    )


def main() -> int:
    ap = argparse.ArgumentParser(description="FCBGA / LGA Warpage, Probe Stroke & PCB Backing-Stiffener Checker")
    ap.add_argument("--pins", type=int, default=1156)
    ap.add_argument("--body-mm", type=float, default=35.0)
    ap.add_argument("--pcb-mm", type=float, default=2.4)
    ap.add_argument("--force-gf", type=float, default=25.0)
    ap.add_argument("--temp-c", type=float, default=125.0)
    ap.add_argument("--coplanarity-mm", type=float, default=0.15)
    ap.add_argument("--no-backing-plate", action="store_true")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    res = evaluate_warpage_and_travel(
        pins=args.pins,
        body_mm=args.body_mm,
        pcb_thickness_mm=args.pcb_mm,
        force_per_pin_gf=args.force_gf,
        temp_c=args.temp_c,
        coplanarity_mm=args.coplanarity_mm,
        backing_plate=not args.no_backing_plate,
    )
    if args.json:
        print(json.dumps(asdict(res), indent=2))
    else:
        print(f"Total Spring Load        : {res.total_force_kgf:.2f} kgf ({res.total_force_n:.1f} N)")
        print(f"Thermal Warpage Adder    : +{res.thermal_warpage_adder_mm:.3f} mm at {res.temp_c:g} C")
        print(f"Estimated PCB Bow        : +{res.estimated_pcb_bow_mm:.3f} mm ({'with' if res.backing_plate else 'WITHOUT'} backing plate)")
        print(f"Min Probe Working Stroke : >= {res.min_recommended_working_travel_mm:.2f} mm")
        print(f"Backing Plate Guidance   : {res.stiffener_recommendation}")
        print(f"Lid Mechanism Guidance   : {res.lid_recommendation}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

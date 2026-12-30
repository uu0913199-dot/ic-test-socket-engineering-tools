#!/usr/bin/env python3
"""Multi-Site HTOL Burn-In Board (BIB) Socket Array, Clamp-Load & Bus-Current Planner.

Zero-dependency reliability & test-hardware planning CLI for JEDEC JESD22-A108 /
AEC-Q100 Burn-In Boards (BIB). Evaluates:
  - Maximum socket site array (cols x rows = max_sites), site-to-site pitch,
    occupied array envelope, and board area utilization (%)
  - Per-site and full-board cumulative spring actuation load (kgf and N) to
    prevent global BIB flexing and BGA/QFN solder-pad fatigue
  - Full-board supply bus current I_total (A), 125% derated edge-connector rating,
    and total chamber thermal dissipation P_total (W) per BIB
  - Temperature-zone housing polymer (PEEK 450G / Torlon 4203 / PEI Ultem) and
    high-temperature spring metallurgy (BeCu / CoNiCr vs. music-wire prohibition)
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from dataclasses import asdict, dataclass


@dataclass(frozen=True)
class HtolBibArrayPlanResult:
    """Multi-site HTOL Burn-In Board (BIB) density, mechanical, and electrical summary."""

    board_usable_x_mm: float
    board_usable_y_mm: float
    socket_keepout_x_mm: float
    socket_keepout_y_mm: float
    aisle_clearance_mm: float
    pins_per_dut: int
    force_gf_per_pin: float
    idd_per_dut_a: float
    vdd_v: float
    ambient_c: float
    site_pitch_x_mm: float
    site_pitch_y_mm: float
    cols: int
    rows: int
    max_sites: int
    occupied_array_x_mm: float
    occupied_array_y_mm: float
    area_utilization_pct: float
    total_active_contacts: int
    force_per_site_kgf: float
    force_per_site_n: float
    total_board_force_kgf: float
    total_board_force_n: float
    power_per_dut_w: float
    total_bus_current_a: float
    derated_bus_design_current_a: float
    total_thermal_power_w: float
    temp_zone_class: str
    housing_material_guidance: str
    spring_alloy_guidance: str
    bib_substrate_and_frame_guidance: str
    power_bus_and_airflow_guidance: str
    dfm_checklist: tuple[str, ...]
    warnings: tuple[str, ...]


def plan_htol_bib_array(
    *,
    board_usable_x_mm: float = 380.0,
    board_usable_y_mm: float = 260.0,
    socket_keepout_x_mm: float = 28.0,
    socket_keepout_y_mm: float = 28.0,
    aisle_clearance_mm: float = 6.0,
    pins_per_dut: int = 64,
    force_gf_per_pin: float = 25.0,
    idd_per_dut_a: float = 1.2,
    vdd_v: float = 3.3,
    ambient_c: float = 150.0,
) -> HtolBibArrayPlanResult:
    """Compute multi-site BIB array capacity, cumulative clamp load, bus current, and material rules."""
    if not 20.0 <= board_usable_x_mm <= 1500.0:
        raise ValueError("board_usable_x_mm must be between 20.0 and 1500.0 mm")
    if not 20.0 <= board_usable_y_mm <= 1500.0:
        raise ValueError("board_usable_y_mm must be between 20.0 and 1500.0 mm")
    if not 4.0 <= socket_keepout_x_mm <= 300.0:
        raise ValueError("socket_keepout_x_mm must be between 4.0 and 300.0 mm")
    if not 4.0 <= socket_keepout_y_mm <= 300.0:
        raise ValueError("socket_keepout_y_mm must be between 4.0 and 300.0 mm")
    if not 0.0 <= aisle_clearance_mm <= 150.0:
        raise ValueError("aisle_clearance_mm must be between 0.0 and 150.0 mm")
    if socket_keepout_x_mm > board_usable_x_mm or socket_keepout_y_mm > board_usable_y_mm:
        raise ValueError("socket keep-out dimensions cannot exceed usable board placement dimensions")
    if isinstance(pins_per_dut, bool) or not isinstance(pins_per_dut, int) or not 1 <= pins_per_dut <= 10000:
        raise ValueError("pins_per_dut must be an integer between 1 and 10000")
    if not 3.0 <= force_gf_per_pin <= 300.0:
        raise ValueError("force_gf_per_pin must be between 3.0 and 300.0 gf")
    if not 0.0 <= idd_per_dut_a <= 500.0:
        raise ValueError("idd_per_dut_a must be between 0.0 and 500.0 A")
    if not 0.1 <= vdd_v <= 2000.0:
        raise ValueError("vdd_v must be between 0.1 and 2000.0 V")
    if not -65.0 <= ambient_c <= 300.0:
        raise ValueError("ambient_c must be between -65.0 and 300.0 C")

    pitch_x = socket_keepout_x_mm + aisle_clearance_mm
    pitch_y = socket_keepout_y_mm + aisle_clearance_mm

    # Fencepost packing inside pre-cleared usable socket placement zone:
    # cols * keepout + (cols - 1) * aisle <= usable
    cols = int(math.floor((board_usable_x_mm + aisle_clearance_mm + 1e-9) / pitch_x))
    rows = int(math.floor((board_usable_y_mm + aisle_clearance_mm + 1e-9) / pitch_y))
    max_sites = cols * rows

    occ_x = cols * socket_keepout_x_mm + max(0, cols - 1) * aisle_clearance_mm
    occ_y = rows * socket_keepout_y_mm + max(0, rows - 1) * aisle_clearance_mm
    util_pct = ((max_sites * socket_keepout_x_mm * socket_keepout_y_mm) / (board_usable_x_mm * board_usable_y_mm)) * 100.0

    total_contacts = max_sites * pins_per_dut
    site_kgf = (pins_per_dut * force_gf_per_pin) / 1000.0
    site_n = site_kgf * 9.80665
    board_kgf = max_sites * site_kgf
    board_n = max_sites * site_n

    dut_power_w = idd_per_dut_a * vdd_v
    i_total_a = max_sites * idd_per_dut_a
    i_derated_a = i_total_a * 1.25
    p_total_w = max_sites * dut_power_w

    warnings: list[str] = []

    # Temperature-zone polymer & spring selection
    if ambient_c > 175.0:
        zone = f"Extreme-Temp HTOL / Grade-0 Burn-In ({ambient_c:g} C > 175 C)"
        housing = "Torlon 4203 / 5030 (PAI) or ceramic-filled CNC PEEK 450G housing (verify long-term creep margin > 175 C)"
        spring = (
            "CoNiCr superalloy high-temperature springs with hard-gold over NiPd plungers "
            "(strictly prohibit standard music-wire and ambient BeCu springs)"
        )
        pcb_mat = "Polyimide BIB laminate (Tg >= 250 C, e.g. Arlon 85N / Nelco N7000-2)"
        warnings.append(
            f"Extreme chamber ambient ({ambient_c:g} C): standard high-Tg FR4 delaminates under 1,000 h dwell; specify Polyimide BIB and CoNiCr springs."
        )
    elif ambient_c >= 125.0:
        zone = f"AEC-Q100 / JEDEC HTOL Chamber Zone ({ambient_c:g} C, >= 125 C)"
        housing = (
            "CNC-machined PEEK 450G or Torlon 4203 (PAI) housing "
            "(avoid 3D-printed resins and low-Tg thermoplastics that creep under continuous preload)"
        )
        spring = (
            "High-temperature heat-treated BeCu or CoNiCr alloy springs "
            "(prohibit standard music-wire springs due to preload stress relaxation >= 125 C)"
        )
        pcb_mat = (
            "High-Tg FR4 (Tg >= 180 C, e.g. Isola 370HR / S1000-2) up to 150 C, or Polyimide BIB >= 155 C"
        )
    elif ambient_c >= 85.0:
        zone = f"Moderate Elevated-Temperature Burn-In ({ambient_c:g} C, 85-124 C)"
        housing = "PEI (Ultem 1000 / 2300) or CNC PEEK 450G housing"
        spring = "Age-hardened BeCu springs recommended for >= 500 h continuous dwell (verify music-wire relaxation > 100 C)"
        pcb_mat = "Mid/High-Tg FR4 BIB laminate (Tg >= 170 C)"
    else:
        zone = f"Ambient / Mild-Thermal Screening ({ambient_c:g} C, < 85 C)"
        housing = "CNC PEEK 450G, PEI (Ultem), or engineering bench polymers matched to cycle life"
        spring = "Standard BeCu or music-wire spring probes matched to DUT terminal finish"
        pcb_mat = "Standard FR4 laminate (Tg >= 150 C)"

    # Mechanical BIB frame & backing plate guidance
    if site_kgf >= 12.0 or board_kgf >= 180.0:
        mech_guidance = (
            f"{pcb_mat}, >= 2.4-3.2 mm board thickness + perimeter extruded-aluminum/SUS304 stiffener frame "
            "and cross-ribs (plus per-site SUS304 backing plates if per-site preload >= 12 kgf)"
        )
    elif board_kgf >= 60.0:
        mech_guidance = (
            f"{pcb_mat}, >= 2.4 mm board thickness + longitudinal stainless/aluminum stiffener bars across the {board_usable_x_mm:g} mm span"
        )
    else:
        mech_guidance = f"{pcb_mat}, >= 2.0-2.4 mm board thickness with standard oven-rail card guides"

    if board_kgf >= 150.0:
        warnings.append(
            f"Cumulative spring reaction across {max_sites} sites reaches {board_kgf:.1f} kgf ({board_n:.0f} N): "
            "add longitudinal/cross BIB stiffener ribs so multi-site clamping does not bow the card in oven rails."
        )

    if aisle_clearance_mm < 5.0:
        warnings.append(
            f"Inter-socket aisle clearance ({aisle_clearance_mm:g} mm < 5.0 mm) restricts manual finger-latch access / loader heads "
            "and increases downstream row thermal shadowing."
        )

    # Electrical bus & chamber airflow guidance
    est_edge_blades = max(2, int(math.ceil(i_derated_a / 15.0)))
    bus_guidance = (
        f"Size VDD/GND bus for {i_total_a:.1f} A continuous ({i_derated_a:.1f} A @ 125% derating -> >= {est_edge_blades} parallel high-temp edge-finger pairs "
        f"or dedicated screw-terminal power busbars), route zonal 4-wire Kelvin VDD_SENSE return, and orient socket airflow channels parallel to oven wind."
    )

    if i_total_a >= 60.0:
        warnings.append(
            f"High total BIB current ({i_total_a:.1f} A): partition VDD into isolated sub-zones with per-site PTC/fuse protection "
            "so a single shorted DUT cannot collapse the full board rail or char gold edge fingers."
        )
    if p_total_w >= 250.0 or dut_power_w >= 5.0:
        warnings.append(
            f"High BIB thermal load ({p_total_w:.1f} W total, {dut_power_w:.2f} W/DUT): align open-top vents or lid heatsink fins parallel to horizontal "
            "chamber airflow and stagger/baffle downstream columns to control Tj delta across rows."
        )

    checklist = (
        f"Confirm oven slot pitch (Z-height clearance above BIB) and rail keep-out margins outside the {board_usable_x_mm:g} x {board_usable_y_mm:g} mm active zone",
        f"Verify {aisle_clearance_mm:g} mm inter-socket aisle supports operator finger clearance or automated BIB loader/unloader tooling",
        "Add per-site current-limiting fuse / PTC + local high-temp ceramic decoupling (X8R / C0G rated for chamber ambient) beside each socket",
        "Route 4-wire Kelvin sense feedback to the burn-in driver so busbar IR drop does not under-bias downstream rows",
        "Lock Pin-1 orientation identically across all rows/columns to eliminate manual loading reversals",
    )

    return HtolBibArrayPlanResult(
        board_usable_x_mm=round(board_usable_x_mm, 2),
        board_usable_y_mm=round(board_usable_y_mm, 2),
        socket_keepout_x_mm=round(socket_keepout_x_mm, 2),
        socket_keepout_y_mm=round(socket_keepout_y_mm, 2),
        aisle_clearance_mm=round(aisle_clearance_mm, 2),
        pins_per_dut=pins_per_dut,
        force_gf_per_pin=round(force_gf_per_pin, 2),
        idd_per_dut_a=round(idd_per_dut_a, 3),
        vdd_v=round(vdd_v, 3),
        ambient_c=round(ambient_c, 1),
        site_pitch_x_mm=round(pitch_x, 2),
        site_pitch_y_mm=round(pitch_y, 2),
        cols=cols,
        rows=rows,
        max_sites=max_sites,
        occupied_array_x_mm=round(occ_x, 2),
        occupied_array_y_mm=round(occ_y, 2),
        area_utilization_pct=round(util_pct, 2),
        total_active_contacts=total_contacts,
        force_per_site_kgf=round(site_kgf, 2),
        force_per_site_n=round(site_n, 2),
        total_board_force_kgf=round(board_kgf, 2),
        total_board_force_n=round(board_n, 1),
        power_per_dut_w=round(dut_power_w, 2),
        total_bus_current_a=round(i_total_a, 2),
        derated_bus_design_current_a=round(i_derated_a, 2),
        total_thermal_power_w=round(p_total_w, 1),
        temp_zone_class=zone,
        housing_material_guidance=housing,
        spring_alloy_guidance=spring,
        bib_substrate_and_frame_guidance=mech_guidance,
        power_bus_and_airflow_guidance=bus_guidance,
        dfm_checklist=checklist,
        warnings=tuple(warnings),
    )


def _format_human(res: HtolBibArrayPlanResult) -> str:
    lines = [
        "=== Multi-Site HTOL Burn-In Board (BIB) Socket Array & Bus Planner ===",
        f"Usable BIB Zone      : {res.board_usable_x_mm:g} x {res.board_usable_y_mm:g} mm",
        f"Socket Keep-Out      : {res.socket_keepout_x_mm:g} x {res.socket_keepout_y_mm:g} mm | Inter-Socket Aisle: {res.aisle_clearance_mm:g} mm",
        f"Site-to-Site Pitch   : {res.site_pitch_x_mm:g} mm (X) x {res.site_pitch_y_mm:g} mm (Y)",
        f"Max BIB Capacity     : {res.cols} cols x {res.rows} rows = {res.max_sites} DUT sites ({res.occupied_array_x_mm:g} x {res.occupied_array_y_mm:g} mm, {res.area_utilization_pct:.1f}% footprint density)",
        "-" * 72,
        f"Per-Site Clamp Load  : {res.pins_per_dut} pins @ {res.force_gf_per_pin:g} gf -> {res.force_per_site_kgf:.2f} kgf ({res.force_per_site_n:.1f} N)",
        f"Full-BIB Clamp Load  : {res.total_board_force_kgf:.2f} kgf ({res.total_board_force_n:.1f} N) across {res.total_active_contacts:,} total probes",
        f"Full-BIB Power Bus   : I_total = {res.total_bus_current_a:.2f} A (design >= {res.derated_bus_design_current_a:.2f} A @ 125%) | VDD = {res.vdd_v:g} V",
        f"Full-BIB Heat Load   : P_total = {res.total_thermal_power_w:.1f} W ({res.power_per_dut_w:.2f} W/DUT) @ {res.ambient_c:g} C chamber ambient",
        "-" * 72,
        f"Thermal Zone         : {res.temp_zone_class}",
        f"Housing Polymer      : {res.housing_material_guidance}",
        f"Spring Metallurgy    : {res.spring_alloy_guidance}",
        f"BIB Laminate & Frame : {res.bib_substrate_and_frame_guidance}",
        f"Bus & Airflow Plan   : {res.power_bus_and_airflow_guidance}",
    ]
    if res.warnings:
        lines.append("\nEngineering Warnings:")
        for w in res.warnings:
            lines.append(f"  ! {w}")
    lines.append("\nMulti-Site HTOL BIB Layout Checklist:")
    for idx, item in enumerate(res.dfm_checklist, 1):
        lines.append(f"  {idx}. {item}")
    lines.append(
        "\nReference HTOL BIB Layout Guide & Open CAD Footprints:\n"
        "  - https://fasticsocket.com/guides/htol-burn-in-board-multi-site-socket-layout-guide\n"
        "  - https://fasticsocket.com/products/burn-in-test-sockets\n"
        "  - https://fasticsocket.com/cases\n"
        "  - https://fasticsocket.com/footprints"
    )
    return "\n".join(lines)


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="htol-bib-array-planner",
        description="Plan multi-site HTOL Burn-In Board (BIB) socket array density, cumulative spring load, supply bus current, and >=125 C polymer/spring metallurgy.",
    )
    p.add_argument("--board-usable-x-mm", type=float, default=380.0, help="Usable BIB placement width X in mm excluding edge fingers/rails (default: 380.0)")
    p.add_argument("--board-usable-y-mm", type=float, default=260.0, help="Usable BIB placement depth Y in mm excluding rail margins (default: 260.0)")
    p.add_argument("--socket-keepout-x-mm", type=float, default=28.0, help="Single socket outer keep-out X in mm (default: 28.0)")
    p.add_argument("--socket-keepout-y-mm", type=float, default=28.0, help="Single socket outer keep-out Y in mm (default: 28.0)")
    p.add_argument("--aisle-clearance-mm", type=float, default=6.0, help="Finger actuation / airflow clearance between adjacent sockets in mm (default: 6.0)")
    p.add_argument("--pins-per-dut", type=int, default=64, help="Active contact pins per DUT site (default: 64)")
    p.add_argument("--force-gf-per-pin", type=float, default=25.0, help="Nominal spring force per pin in gf (default: 25.0)")
    p.add_argument("--idd-per-dut-a", type=float, default=1.2, help="Operating burn-in current per DUT in Amperes (default: 1.2)")
    p.add_argument("--vdd-v", type=float, default=3.3, help="Supply bias voltage VDD in Volts (default: 3.3)")
    p.add_argument("--ambient-c", type=float, default=150.0, help="Chamber burn-in ambient temperature in C (default: 150.0)")
    p.add_argument("--json", action="store_true", help="Emit structured JSON output")
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        res = plan_htol_bib_array(
            board_usable_x_mm=args.board_usable_x_mm,
            board_usable_y_mm=args.board_usable_y_mm,
            socket_keepout_x_mm=args.socket_keepout_x_mm,
            socket_keepout_y_mm=args.socket_keepout_y_mm,
            aisle_clearance_mm=args.aisle_clearance_mm,
            pins_per_dut=args.pins_per_dut,
            force_gf_per_pin=args.force_gf_per_pin,
            idd_per_dut_a=args.idd_per_dut_a,
            vdd_v=args.vdd_v,
            ambient_c=args.ambient_c,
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

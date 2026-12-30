# IC Test Socket Engineering Tools (`ic-test-socket-engineering-tools`)

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.25623467.svg)](https://doi.org/10.5281/zenodo.25623467)

Nine zero-dependency Python CLI calculators and structured DFM reference checklists for silicon validation, ATE load-board, PCB layout, and reliability engineers designing or sourcing custom IC test sockets and burn-in fixtures.

Maintained by **Fast IC Socket** ([fasticsocket.com](https://fasticsocket.com)) — custom IC test sockets verified against approved package drawings for programming, post-silicon bring-up, open/short checks, burn-in/HTOL, and 4-wire Kelvin power testing.

## Install (`pip` / CLI)

Requires Python 3.10+ (zero third-party runtime dependencies):

```bash
pip install --upgrade ic-test-socket-engineering-tools

# 9 installed console commands:
socket-force-estimator --pins 256 --force-gf 35 --pitch-mm 0.5 --temp-c 125
fcbga-warpage-calc --pins 1760 --body-mm 42.5 --pcb-mm 2.4 --force-gf 25 --temp-c 125
pcb-keepout-rfq --package QFN --pins 64 --body-x 9 --body-y 9 --pitch-mm 0.5 --env chamber
soic-cavity-matcher --pins 8 --pitch-mm 1.27 --body-mm 5.3 --span-mm 8.0
burnin-polymer-selector --temp-c 150 --pitch-mm 0.5 --pins 256 --hours 1000
kelvin-creepage-sizer --voltage-v 1200 --current-a 40 --pulse-a 120 --duty 0.1 --package TO-247-4L
rf-socket-bandwidth-calc --freq-ghz 14 --pitch-mm 0.5 --z0-ohm 50
bga-stiffener-bow-calc --pin-count 620 --force-gf-per-pin 28 --span-mm 48 --pcb-thickness-mm 1.6 --stiffener-thickness-mm 4.0
htol-bib-array-planner --board-usable-x-mm 380 --board-usable-y-mm 260 --socket-keepout-x-mm 28 --socket-keepout-y-mm 28 --aisle-clearance-mm 6 --pins-per-dut 64 --ambient-c 150
```

Every CLI supports `--json` for CI pipelines, PCB DFM scripts, and spreadsheet automation.

## Included CLI Tools & Reference Files

1. **[`socket_force_estimator.py`](socket_force_estimator.py)** (`socket-force-estimator`) — Estimates total spring-probe actuation force (`gf`, `N`, `kgf`), lid actuation class, PCB backing-plate risk, and indicative housing construction notes (3D-printed body option vs. CNC PEEK/Torlon).
   - Interactive web version: [Actuation Force & Construction Estimator](https://fasticsocket.com/specs#force-estimator)
2. **[`fcbga_warpage_stiffener_calculator.py`](fcbga_warpage_stiffener_calculator.py)** (`fcbga-warpage-calc`) — Budgets FCBGA/LGA substrate coplanarity, elevated-temperature thermal warpage, FR4 test-board flexural bow, and minimum recommended spring-probe working travel (`mm`).
   - Interactive web version: [FCBGA / LGA Warpage, Probe Stroke & PCB Stiffener Checker](https://fasticsocket.com/specs#warpage-travel-calculator)
   - Companion 54-package 3D STEP & 2D DXF keep-out library (merged in `joanbono/awesome-kicad#71`): [ic-test-socket-3d-step-library](https://github.com/uu0913199-dot/ic-test-socket-3d-step-library) · [Web 3D CAD Preview & Downloads](https://fasticsocket.com/footprints)
3. **[`pcb_keepout_rfq_builder.py`](pcb_keepout_rfq_builder.py)** (`pcb-keepout-rfq`) — Sizes preliminary PCB keep-out envelopes around BGA/QFN/WLCSP/TO-247/QFP packages, routes to the matching fixture family (`CONTINUITY`, `BURN_IN`, `AI_OPEN_SHORT`, `POWER`), and generates a copy-ready RFQ brief.
   - Interactive web version: [PCB Keep-Out & RFQ Checklist Builder](https://fasticsocket.com/specs#rfq-pack-builder)
4. **[`soic_cavity_matcher.py`](soic_cavity_matcher.py)** (`soic-cavity-matcher`, *added in `v1.3.0`*) — Distinguishes `SOIC-N (150 mil)`, `SOIC-W / EIAJ (208 mil)`, `SOIC-WB (300 mil)`, `TSSOP (4.4 mm)`, `MSOP/SSOP (3.0 mm)`, and `QSOP` gull-wing cavities by body width and lead tip-to-tip span so sockets are never ordered by pin count alone.
   - Reference hub: [SOIC, SOP & TSSOP Test Sockets](https://fasticsocket.com/packages/soic-sop-tssop-test-sockets)
5. **[`burnin_polymer_selector.py`](burnin_polymer_selector.py)** (`burnin-polymer-selector`, *added in `v1.4.0`*) — Pre-screens Burn-In / HTOL / HAST housing polymers (`PEEK 450G`, `Torlon 4203/5030 PAI`, `PEI / Ultem`, or room-temperature bench polymers), high-temperature BeCu spring metallurgy, and a 6-item Burn-In RFQ checklist.
   - Product hub & polymer guide: [Burn-In & HTOL Test Sockets](https://fasticsocket.com/products/burn-in-test-sockets) · [PEEK 450G vs. Torlon & Ultem Guide](https://fasticsocket.com/guides/htol-burn-in-socket-materials-peek-torlon)
   - Companion KiCad 8/9/10 keep-out footprints (`.pretty` + 54 AP214 STEP, MIT): [kicad-ic-test-socket-footprints](https://github.com/uu0913199-dot/kicad-ic-test-socket-footprints)
6. **[`kelvin_creepage_sizer.py`](kelvin_creepage_sizer.py)** (`kelvin-creepage-sizer`, *added in `v1.5.0`*) — Sizes SiC MOSFET, GaN HEMT, and IGBT power test sockets (`TO-247-4L`, `TO-247-3L`, `TOLL-8L`, `D2PAK-7L`, `DPAK-3L`, `LFPAK56`). Quantifies 2-wire vs. 4-wire Kelvin `RDS(on)` error, parallel Force probes + isolated Kelvin-Source (`KS`) sense topology, air clearance, surface creepage, and milled PEEK barrier rib depth.
   - Product hub & interactive sizer: [High-Voltage & High-Current Kelvin Power Sockets](https://fasticsocket.com/products/high-voltage-high-current-test-sockets) · [Kelvin & RF Power Calculator](https://fasticsocket.com/specs#rf-power-calculator)
7. **[`rf_socket_bandwidth_calc.py`](rf_socket_bandwidth_calc.py)** (`rf-socket-bandwidth-calc`, *added in `v1.6.0`*) — Uses 2-port complex ABCD-to-S parameter conversion to estimate contact self-inductance `L` (`nH`), shunt capacitance `C` (`pF`), insertion loss `|S21|` (`dB`), return loss `|S11|` (`dB`), `-1 dB` / `-3 dB` bandwidths (`GHz`), and `λ/4` resonance across standard spring probes, short-barrel RF probes, elastomer interposers, and 50-Ω coaxial GSG blocks.
   - Interactive web sizer & RF SiP hub: [RF Bandwidth & Contact Inductance Calculator](https://fasticsocket.com/specs#rf-power-calculator) · [SiP & RF Module Test Sockets](https://fasticsocket.com/packages/sip-mcm-module-test-sockets)
8. **[`bga_stiffener_bow_calc.py`](bga_stiffener_bow_calc.py)** (`bga-stiffener-bow-calc`, *new in `v1.7.0`*) — Analytical Roark fixed-fixed central-patch flexural checker for large BGA / FCBGA bring-up and ATE load boards. Compares bare FR4 center deflection `delta_FR4` (`mm` and `%` of rated probe working travel) against an unbonded dual-plate stack with an underside SUS304 stainless-steel backing stiffener (`(EI)_eq`, stiffening factor `X`, `delta_stiffened`), and classifies center-ball open-circuit risk (`PASS`, `MARGINAL`, or `HIGH_OPEN_RISK — ADD >=4mm SUS304 BACKING STIFFENER`).
   - Companion engineering guide & sanitized build cases: [3-Plate BGA Guide-Plate Design (CNC PEEK 450G vs. FR4) & Backing Stiffeners](https://fasticsocket.com/guides/bga-three-plate-peek-vs-fr4-guide-plate-design) · [Sanitized Engineering Reference Cases](https://fasticsocket.com/cases)
9. **[`htol_bib_array_planner.py`](htol_bib_array_planner.py)** (`htol-bib-array-planner`, *new in `v1.7.0`*) — Multi-site HTOL Burn-In Board (BIB) layout, clamp-force, and power-bus planner. Computes maximum site grid (`cols × rows = max_sites`) from usable BIB area, socket keep-out, and finger/airflow aisle clearance; totals full-board cumulative spring preload (`kgf` / `N`), continuous `VDD` bus current `I_total` (`A` + 125% derated edge-finger rating), and chamber heat load `P_total` (`W`); and outputs temperature-zone rules for `PEEK 450G / Torlon 4203` housings and `BeCu / CoNiCr` high-temperature springs (flagging music-wire relaxation `>= 125 °C`).
   - Companion BIB layout guide: [Multi-Site HTOL Burn-In Board (BIB) Socket Layout, Clamp Force & Airflow Guide](https://fasticsocket.com/guides/htol-burn-in-board-multi-site-socket-layout-guide) · [Engineering Calculators & Specs](https://fasticsocket.com/specs)
10. **[`rfq_input_checklist.csv`](rfq_input_checklist.csv)** & **[`probe_tip_selection_matrix.csv`](probe_tip_selection_matrix.csv)** — Bundled CSV reference matrices covering BGA/FCBGA, QFN/DFN, WLCSP, Burn-In/HTOL, and TO-247 Kelvin RFQ inputs plus terminal-to-plunger tip geometry selection.
    - Engineering checklists: [Test Socket RFQ Checklist](https://fasticsocket.com/guides/test-socket-rfq-checklist#rfq-template) · [Spring Probe Contact Selection Guide](https://fasticsocket.com/guides/pogo-pin-contact-selection-guide)

## Quick Start Examples (`v1.7.0` New CLIs)

### 1. Check 620-Ball BGA Load-Board Bow (`1.6 mm` FR4 Bare vs. `4.0 mm` SUS304 Backing Plate)

```bash
# Unbacked 1.6 mm FR4 board -> flags HIGH_OPEN_RISK (>50% probe working travel lost at center)
bga-stiffener-bow-calc \
  --pin-count 620 \
  --force-gf-per-pin 28.0 \
  --span-mm 48.0 \
  --pcb-thickness-mm 1.6 \
  --stiffener-thickness-mm 0 \
  --working-travel-mm 0.45

# Add 4.0 mm SUS304 backing stiffener -> >160x rigidity gain, <0.002 mm bow (PASS)
bga-stiffener-bow-calc \
  --pin-count 620 \
  --force-gf-per-pin 28.0 \
  --span-mm 48.0 \
  --pcb-thickness-mm 1.6 \
  --stiffener-thickness-mm 4.0 \
  --working-travel-mm 0.45 \
  --json
```

### 2. Plan a `+150 °C` Multi-Site HTOL Burn-In Board (BIB)

```bash
htol-bib-array-planner \
  --board-usable-x-mm 380.0 \
  --board-usable-y-mm 260.0 \
  --socket-keepout-x-mm 28.0 \
  --socket-keepout-y-mm 28.0 \
  --aisle-clearance-mm 6.0 \
  --pins-per-dut 64 \
  --force-gf-per-pin 25.0 \
  --idd-per-dut-a 1.2 \
  --vdd-v 3.3 \
  --ambient-c 150.0
```

Run the full test suite locally:

```bash
pytest -q
```

## Engineering Notes

- Total spring force scales linearly with active probe count (`total_gf = pins * force_per_pin_gf`). Above ~5 kgf (~49 N) per site, evaluate lid deflection and test-PCB bowing; above ~12–15 kgf (~118–147 N) per site, rotary floating pressure plates and rigid underside SUS304/anodized-aluminum backing stiffeners (with an insulating Mylar/FR4 spacer) prevent center-ball stroke loss.
- Across dense multi-site Burn-In Boards (e.g., 32–77 sockets per card), per-site spring loads accumulate to 100–250+ kgf per BIB and `VDD` bus currents often exceed 60–100 A — requiring longitudinal BIB stiffener ribs, zonal 4-wire Kelvin sense traces, and per-site fuse/PTC isolation.
- All outputs are **indicative pre-layout engineering guidance** and must be verified against the approved package outline drawing (POD), probe datasheet, PCB stack-up, and chamber thermal profile.

## Related Engineering Resources

- [Engineering Calculators & Material Specs Hub](https://fasticsocket.com/specs)
- [54-Package 3D STEP / 2D DXF / KiCad Keep-Out Footprints](https://fasticsocket.com/footprints)
- [Sanitized Custom Socket & Fixture Reference Cases](https://fasticsocket.com/cases)
- [3-Plate BGA Guide-Plate Design: CNC PEEK 450G vs. FR4](https://fasticsocket.com/guides/bga-three-plate-peek-vs-fr4-guide-plate-design)
- [Multi-Site HTOL Burn-In Board (BIB) Socket Layout Guide](https://fasticsocket.com/guides/htol-burn-in-board-multi-site-socket-layout-guide)
- [Elastomer vs. Spring Probe (Pogo Pin) IC Test Sockets](https://fasticsocket.com/guides/spring-probe-vs-elastomer-ic-test-sockets)
- [Four-Wire Kelvin Measurement in IC & Power Test Sockets](https://fasticsocket.com/guides/kelvin-four-wire-measurement-ic-test-sockets)
- [Second-Source Drop-In Socket Compatibility (Avoid PCB Respin)](https://fasticsocket.com/second-source)

# IC Test Socket Engineering Tools (`ic-test-socket-engineering-tools`)

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.25623467.svg)](https://doi.org/10.5281/zenodo.25623467)

Practical, zero-dependency engineering utilities and structured reference checklists for hardware, test, and reliability engineers designing or sourcing custom IC test sockets and fixtures.

Maintained by **Fast IC Socket** ([fasticsocket.com](https://fasticsocket.com)) — custom IC test sockets for programming, open/short checks, burn-in/HTOL, and high-voltage/high-current power testing.

## Install (`pip` / CLI)

Requires Python 3.10+ (zero runtime dependencies):

```bash
pip install ic-test-socket-engineering-tools
# Installed console commands:
socket-force-estimator --pins 256 --force-gf 35 --pitch-mm 0.5 --temp-c 125
fcbga-warpage-calc --pins 1760 --body-mm 42.5 --pcb-mm 2.4 --force-gf 25 --temp-c 125
pcb-keepout-rfq --package QFN --pins 64 --body-x 9 --body-y 9 --pitch-mm 0.5 --env chamber
soic-cavity-matcher --pins 8 --pitch-mm 1.27 --body-mm 5.3 --span-mm 8.0
burnin-polymer-selector --temp-c 150 --pitch-mm 0.5 --pins 256 --hours 1000
kelvin-creepage-sizer --voltage-v 1200 --current-a 40 --pulse-a 120 --duty 0.1 --package TO-247-4L
rf-socket-bandwidth-calc --freq-ghz 14 --pitch-mm 0.5 --z0-ohm 50
```

Or run the standalone scripts directly from a checkout:

## Included Tools & Reference Files

1. **[`socket_force_estimator.py`](socket_force_estimator.py)** — Python CLI & importable module to estimate total spring-probe actuation force (`gf`, `N`, `kgf`), lid actuation class, PCB backing-plate risk, and indicative housing material/method review notes (3D-printed body option vs. CNC PEEK/Torlon).
   - Interactive web version: [Actuation Force & Construction Estimator](https://fasticsocket.com/specs#force-estimator)
2. **[`fcbga_warpage_stiffener_calculator.py`](fcbga_warpage_stiffener_calculator.py)** — Python CLI & importable module to budget FCBGA/LGA substrate coplanarity, elevated-temperature thermal warpage, FR4 test-board flexural bow (with vs. without an underside metal backing stiffener), and minimum recommended spring-probe working travel (`mm`).
   - Interactive web version: [FCBGA / LGA Warpage, Probe Stroke & PCB Stiffener Checker](https://fasticsocket.com/specs#warpage-travel-calculator)
   - Companion 54-package 3D STEP & 2D DXF library (merged in `joanbono/awesome-kicad#71`): [ic-test-socket-3d-step-library](https://github.com/uu0913199-dot/ic-test-socket-3d-step-library)
3. **[`pcb_keepout_rfq_builder.py`](pcb_keepout_rfq_builder.py)** — Python CLI & importable module to size preliminary PCB keep-out envelopes around BGA/QFN/WLCSP/TO-247/QFP packages, route to the matching fixture family (`CONTINUITY`, `BURN_IN`, `AI_OPEN_SHORT`, `POWER`), and generate a copy-ready RFQ brief + pre-filled URL.
   - Interactive web version: [PCB Keep-Out & RFQ Checklist Builder](https://fasticsocket.com/specs#rfq-pack-builder)
4. **[`soic_cavity_matcher.py`](soic_cavity_matcher.py)** *(added in `v1.3.0`)* — Python CLI & importable module to distinguish `SOIC-N (150 mil)`, `SOIC-W / EIAJ (208 mil)`, `SOIC-WB (300 mil)`, `TSSOP (4.4 mm)`, `MSOP/SSOP (3.0 mm)`, and `QSOP` gull-wing cavities so sockets are never ordered by pin count alone.
   - Reference hub & FAQs: [SOIC, SOP & TSSOP Test Sockets](https://fasticsocket.com/packages/soic-sop-tssop-test-sockets)
5. **[`burnin_polymer_selector.py`](burnin_polymer_selector.py)** *(added in `v1.4.0`)* — Python CLI & importable module to pre-screen Burn-In / HTOL / HAST housing polymers (`PEEK 450G`, `Torlon 4203/5030 PAI`, `PEI / Ultem`, or room-temperature bench polymers), high-temperature BeCu spring metallurgy, BIB backing-plate thresholds, and a 6-item Burn-In RFQ checklist.
   - Product hub & polymer guide: [Burn-In & HTOL Test Sockets](https://fasticsocket.com/products/burn-in-test-sockets) · [PEEK 450G vs. Torlon & Ultem Guide](https://fasticsocket.com/guides/htol-burn-in-socket-materials-peek-torlon)
   - Companion KiCad 8/9/10 keep-out footprints (`.pretty` + 54 AP214 STEP, MIT): [kicad-ic-test-socket-footprints](https://github.com/uu0913199-dot/kicad-ic-test-socket-footprints)
6. **[`kelvin_creepage_sizer.py`](kelvin_creepage_sizer.py)** *(added in `v1.5.0`)* — Python CLI & importable module for SiC MOSFET, GaN HEMT, and IGBT power test sockets (`TO-247-4L`, `TO-247-3L`, `TOLL-8L`, `D2PAK-7L`, `DPAK-3L`, `LFPAK56`). Quantifies 2-wire vs. 4-wire Kelvin `RDS(on)` error, sizes parallel Te-Cu Force probes + isolated Kelvin-Source (`KS`) sense topology, estimates air-clearance & surface-creepage targets, and checks milled PEEK anti-creepage barrier depth alongside verified `catalog.json` PCB keep-outs.
   - Product hub & interactive sizer: [High-Voltage & High-Current Kelvin Power Sockets](https://fasticsocket.com/products/high-voltage-high-current-test-sockets) · [Kelvin & RF Power Calculator](https://fasticsocket.com/specs#rf-power-calculator)
7. **[`rf_socket_bandwidth_calc.py`](rf_socket_bandwidth_calc.py)** *(new in `v1.6.0`)* — Python CLI & importable module for RF, 5G FR1/FR2, Wi-Fi 7, radar IF/mmWave, and high-speed PCIe / 112G PAM4 SerDes IC test sockets. Uses 2-port complex ABCD-to-S parameter conversion to estimate contact self-inductance `L` (`nH`), shunt capacitance `C` (`pF`), insertion loss `|S21|` (`dB`), return loss `|S11|` (`dB`), `-1 dB` / `-3 dB` bandwidths (`GHz`), and `λ/4` self-resonance across standard spring probes, short-barrel RF probes, conductive elastomer interposers, and 50-Ω coaxial GSG probe blocks.
   - Interactive web sizer & RF SiP hub: [RF Bandwidth & Contact Inductance Calculator](https://fasticsocket.com/specs#rf-power-calculator) · [SiP & RF Module Test Sockets](https://fasticsocket.com/packages/sip-mcm-module-test-sockets)
8. **[`rfq_input_checklist.csv`](rfq_input_checklist.csv)** — Structured RFQ input matrix covering BGA/FCBGA, QFN/DFN, WLCSP, Burn-In/HTOL, and TO-247/Power Kelvin sockets.
   - Plain-text copyable RFQ template: [Test Socket RFQ Checklist](https://fasticsocket.com/guides/test-socket-rfq-checklist#rfq-template)
9. **[`probe_tip_selection_matrix.csv`](probe_tip_selection_matrix.csv)** — Reference mapping from IC terminal geometry (solder balls, flat ENIG pads, gull-wing leads, Kelvin tabs) to spring-probe tip shapes (crown, cup, chisel, flat, Kelvin).
   - Engineering guide with BGA contact example: [Spring Probe Contact Selection Guide](https://fasticsocket.com/guides/pogo-pin-contact-selection-guide)

## Quick Start (Python 3.10+)

No external packages required.

```bash
python3 socket_force_estimator.py --pins 256 --force-gf 35 --pitch-mm 0.5 --temp-c 125
python3 pcb_keepout_rfq_builder.py --package QFN --pins 64 --body-x 9 --body-y 9 --pitch-mm 0.5 --env chamber
python3 fcbga_warpage_stiffener_calculator.py --pins 1760 --body-mm 42.5 --pcb-mm 2.4 --force-gf 25 --temp-c 125
```

Example JSON output for CI or spreadsheet integration:

```bash
python3 socket_force_estimator.py --pins 144 --force-gf 30 --pitch-mm 0.8 --temp-c 25 --json
python3 pcb_keepout_rfq_builder.py --package TO_POWER --pins 4 --body-x 16 --body-y 21 --pitch-mm 2.54 --env power --second-source --json
```

Run unit tests:

```bash
pytest -q
```

## Engineering Notes

- Total spring force scales linearly with active probe count (`total_gf = pins * force_per_pin_gf`). Above ~5 kgf (~49 N), evaluate lid deflection and test-PCB bowing carefully; above ~15 kgf (~147 N), rotary screw-down floating pressure plates and rigid bottom backing/stiffener plates are typically required to preserve corner contact on large packages.
- All outputs are **indicative engineering review guidance** and must be verified against the specific package drawing, probe datasheet, PCB stack-up, and thermal profile.

## Related Resources

- [BGA & FCBGA Test Sockets](https://fasticsocket.com/packages/bga-test-sockets)
- [TO-247 & Power Module Test Sockets](https://fasticsocket.com/packages/to-247-power-module-sockets)
- [Burn-In & HTOL Test Sockets](https://fasticsocket.com/products/burn-in-test-sockets)
- [Second-Source Footprint Compatibility](https://fasticsocket.com/second-source)
- [Engineering Specs & Materials Matrix](https://fasticsocket.com/specs)
- [Elastomer vs. Spring Probe (Pogo Pin) IC Test Sockets](https://fasticsocket.com/guides/spring-probe-vs-elastomer-ic-test-sockets)
- [IC Programming Socket vs. Production Test Socket](https://fasticsocket.com/guides/ic-programming-socket-vs-production-test-socket)
- [QFN Socket & Footprint Adapter Guide](https://fasticsocket.com/guides/qfn-socket-and-footprint-adapter-guide)
- [Four-Wire Kelvin Measurement in IC & Power Test Sockets](https://fasticsocket.com/guides/kelvin-four-wire-measurement-ic-test-sockets)

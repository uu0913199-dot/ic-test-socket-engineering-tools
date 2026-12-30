# Changelog

All notable changes to `ic-test-socket-engineering-tools` are documented in this file.

## [1.7.0] - 2026-12-30

### Added
- **`bga-stiffener-bow-calc` (`bga_stiffener_bow_calc.py`)**: Zero-dependency solid-mechanics CLI to evaluate large BGA / FCBGA test-board center flexural deflection (`delta_FR4` vs. `delta_stiffened`), unbonded dual-plate composite flexural rigidity `(EI)_eq` with an underside SUS304 backing stiffener, stiffening factor (`X`), probe working-travel loss percentage, minimum recommended SUS304 plate gauge, and stroke-loss risk tier (`PASS` / `MARGINAL` / `HIGH_OPEN_RISK — ADD >=4mm SUS304 BACKING STIFFENER`).
- **`htol-bib-array-planner` (`htol_bib_array_planner.py`)**: Zero-dependency multi-site HTOL Burn-In Board (BIB) planner calculating maximum site grid (`cols x rows = max_sites`), site-to-site pitch, full-board cumulative spring preload (`kgf` / `N`), total `VDD` supply bus current `I_total` (`A` + 125% derated rating), total chamber heat dissipation `P_total` (`W`), and temperature-zone polymer/spring alloy rules (`PEEK 450G / Torlon 4203` + `BeCu / CoNiCr` springs >= 125 C, prohibiting music-wire springs).
- Unit test suites `test_bga_stiffener_bow_calc.py` and `test_htol_bib_array_planner.py` covering boundary geometry, thermal zones, `--json` serialization, and input validation.
- Canonical documentation links in `README.md` and `pyproject.toml` to the 3-plate BGA guide, multi-site HTOL BIB layout guide, and sanitized `/cases` reference archive.

## [1.6.0] - 2026-12-25

### Added
- **`rf-socket-bandwidth-calc` (`rf_socket_bandwidth_calc.py`)**: 2-port complex ABCD-to-S parameter calculator for RF & high-speed NRZ/PAM4 SerDes IC test sockets (`|S21|`, `|S11|`, `-1 dB` / `-3 dB` bandwidths, and `lambda/4` resonance).

## [1.5.0] - 2026-12-25

### Added
- **`kelvin-creepage-sizer` (`kelvin_creepage_sizer.py`)**: 4-wire Kelvin `RDS(on)` error, parallel Te-Cu Force probe count, and high-voltage PEEK anti-creepage barrier rib sizer for `TO-247-4L`, `TOLL-8L`, `D2PAK-7L`, and `LFPAK56`.

## [1.4.0] - 2026-12-25

### Added
- **`burnin-polymer-selector` (`burnin_polymer_selector.py`)**: Burn-In / HTOL / HAST housing polymer (`PEEK 450G`, `Torlon PAI`, `Ultem PEI`) and spring metallurgy selector.

## [1.3.0] - 2026-12-24

### Added
- **`soic-cavity-matcher` (`soic_cavity_matcher.py`)**: Gull-wing cavity discriminator for `SOIC-N (150 mil)`, `SOIC-W (208 mil)`, `SOIC-WB (300 mil)`, `TSSOP`, `MSOP/SSOP`, and `QSOP`.

## [1.2.0] - 2026-12-20

### Added
- **`fcbga-warpage-calc` (`fcbga_warpage_stiffener_calculator.py`)**: FCBGA/LGA thermal warpage, coplanarity, and spring-probe working-travel calculator.

## [1.1.0] - 2026-12-19

### Added
- **`socket-force-estimator`** and **`pcb-keepout-rfq`** CLIs plus `rfq_input_checklist.csv` and `probe_tip_selection_matrix.csv`.

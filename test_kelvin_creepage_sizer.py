import json
import pytest

from kelvin_creepage_sizer import main, size_kelvin_power_socket


def test_to247_4l_1200v_sic_requires_barrier_and_kelvin_source():
    res = size_kelvin_power_socket(
        voltage_v=1200.0,
        current_a=40.0,
        pulse_a=120.0,
        duty=0.10,
        package="TO-247-4L",
        rds_target_mohm=16.0,
    )
    assert res.anti_creepage_barrier_required is True
    assert res.min_barrier_rib_depth_mm > 3.0
    assert res.min_force_probes_per_pole >= 4
    assert "Kelvin-Source (KS)" in res.kelvin_sense_topology
    assert res.catalog_keepout_mm == "38.0 x 43.0"
    assert any("heatsink window" in w for w in res.warnings)


def test_low_voltage_wide_gap_needs_no_barrier():
    res = size_kelvin_power_socket(
        voltage_v=48.0,
        current_a=10.0,
        package="TO-247-3L",
        lead_gap_mm=4.5,
        rds_target_mohm=25.0,
    )
    assert res.anti_creepage_barrier_required is False
    assert res.min_barrier_rib_depth_mm == 0.0
    assert res.min_force_probes_per_pole == 1
    assert res.est_two_wire_error_pct == 100.0


def test_toll_8l_smd_power_keepout_and_gap():
    res = size_kelvin_power_socket(
        voltage_v=650.0,
        current_a=25.0,
        package="TOLL-8L",
    )
    assert res.catalog_keepout_mm == "32.0 x 33.7"
    assert res.anti_creepage_barrier_required is True
    assert any("air clearance" in w for w in res.warnings)


def test_cli_json_and_error_exit(capsys):
    rc = main(["--voltage-v", "800", "--current-a", "30", "--package", "D2PAK-7L", "--json"])
    assert rc == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["package"] == "D2PAK-7L"
    assert payload["catalog_keepout_mm"] == "32.2 x 37.2"
    assert payload["anti_creepage_barrier_required"] is True

    rc_bad = main(["--voltage-v", "5000", "--current-a", "10"])
    assert rc_bad == 2


def test_invalid_inputs_raise():
    with pytest.raises(ValueError):
        size_kelvin_power_socket(voltage_v=5.0, current_a=10.0)
    with pytest.raises(ValueError):
        size_kelvin_power_socket(voltage_v=600.0, current_a=10.0, package="UNKNOWN")

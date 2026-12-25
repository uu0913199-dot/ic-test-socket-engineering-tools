import json
import pytest

from burnin_polymer_selector import main, select_burnin_polymer


def test_fine_pitch_htol_selects_peek_450g():
    res = select_burnin_polymer(temp_c=150.0, pitch_mm=0.40, pins=144, hours=1000, force_per_pin_gf=25.0)
    assert "PEEK 450G" in res.primary_polymer
    assert "music-wire" in res.spring_metallurgy
    assert any("Fine pitch" in w for w in res.warnings)


def test_high_temp_or_high_load_selects_torlon():
    res = select_burnin_polymer(temp_c=165.0, pitch_mm=0.80, pins=676, hours=1000, force_per_pin_gf=28.0)
    assert "Torlon" in res.primary_polymer
    assert res.total_force_kgf > 15.0
    assert "backing stiffener" in res.bib_actuation_note


def test_moderate_pitch_burnin_selects_ultem_or_peek():
    res = select_burnin_polymer(temp_c=125.0, pitch_mm=1.27, pins=16, hours=500)
    assert "Ultem" in res.primary_polymer


def test_room_temp_coarse_pitch_bench():
    res = select_burnin_polymer(temp_c=25.0, pitch_mm=1.27, pins=8, hours=24)
    assert "3D-Printed" in res.primary_polymer
    assert "ambient" in res.spring_metallurgy.lower()


def test_hast_flag_adds_humidity_warning():
    res = select_burnin_polymer(temp_c=130.0, pitch_mm=0.50, pins=64, hours=96, hast_humidity=True)
    assert "PEEK 450G" in res.primary_polymer
    assert any("HAST" in w for w in res.warnings)


def test_cli_json_and_validation(capsys):
    rc = main(["--temp-c", "150", "--pitch-mm", "0.5", "--pins", "256", "--json"])
    assert rc == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["pins"] == 256
    assert "PEEK 450G" in payload["primary_polymer"]

    rc_bad = main(["--temp-c", "400", "--pitch-mm", "0.5"])
    assert rc_bad == 2


def test_invalid_inputs_raise():
    with pytest.raises(ValueError):
        select_burnin_polymer(temp_c=125.0, pitch_mm=0.10)
    with pytest.raises(ValueError):
        select_burnin_polymer(temp_c=125.0, pitch_mm=0.50, pins=0)

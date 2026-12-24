import json

import pytest

from soic_cavity_matcher import main, match_gull_wing_cavity


def test_soic8_208mil_wide_spi_flash():
    res = match_gull_wing_cavity(pins=8, pitch_mm=1.27, body_width_mm=5.3, lead_span_mm=8.0)
    assert res.matched_family == "SOIC-W / EIAJ (208 mil)"
    assert not res.warnings


def test_soic8_150mil_narrow_distinct_from_208mil():
    r150 = match_gull_wing_cavity(pins=8, pitch_mm=1.27, body_width_mm=3.9, lead_span_mm=6.0)
    r208 = match_gull_wing_cavity(pins=8, pitch_mm=1.27, body_width_mm=5.3, lead_span_mm=8.0)
    assert r150.matched_family == "SOIC-N (150 mil)"
    assert r150.matched_family != r208.matched_family


def test_soic16w_300mil():
    res = match_gull_wing_cavity(pins=16, pitch_mm=1.27, body_width_mm=7.5, lead_span_mm=10.3)
    assert res.matched_family == "SOIC-WB (300 mil)"
    assert not res.warnings


def test_tssop16_exposed_pad():
    res = match_gull_wing_cavity(pins=16, pitch_mm=0.65, body_width_mm=4.4, lead_span_mm=6.4, exposed_pad=True)
    assert res.matched_family == "TSSOP (4.4 mm body)"
    assert any("coplanarity" in c.lower() for c in res.checks)
    assert any("thermal pad" in c.lower() for c in res.checks)


def test_missing_body_width_is_ambiguous_with_warning():
    res = match_gull_wing_cavity(pins=8, pitch_mm=1.27)
    assert res.matched_family is None
    assert len(res.candidate_families) == 3
    assert any("Body width not provided" in w for w in res.warnings)


def test_mismatched_body_and_span_returns_no_match():
    res = match_gull_wing_cavity(pins=8, pitch_mm=1.27, body_width_mm=3.9, lead_span_mm=8.0)
    assert res.matched_family is None
    assert res.candidate_families == ()


def test_invalid_inputs_raise():
    with pytest.raises(ValueError):
        match_gull_wing_cavity(pins=7, pitch_mm=1.27)
    with pytest.raises(ValueError):
        match_gull_wing_cavity(pins=8, pitch_mm=0.1)


def test_cli_json_output(capsys):
    code = main(["--pins", "16", "--pitch-mm", "0.635", "--body-mm", "3.9", "--span-mm", "6.0", "--json"])
    assert code == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["matched_family"] == "QSOP / SSOP-150mil"

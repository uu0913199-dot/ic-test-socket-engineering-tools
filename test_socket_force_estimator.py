import json
import subprocess
import sys
from pathlib import Path

import pytest

KIT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(KIT_DIR))

from socket_force_estimator import estimate_socket_force, main  # noqa: E402


def test_room_temp_coarse_pitch_recommends_printed_review():
    est = estimate_socket_force(pins=48, force_per_pin_gf=30.0, pitch_mm=0.8, temp_c=25.0)
    assert est.total_force_gf == 1440.0
    assert est.total_force_kgf == 1.44
    assert "3D-printed" in est.construction_review
    assert "Hand clip" in est.recommended_actuation
    assert est.warnings == ()


def test_high_pin_count_burn_in_triggers_cnc_backing_plate_and_warnings():
    est = estimate_socket_force(pins=1200, force_per_pin_gf=30.0, pitch_mm=0.3, temp_c=150.0)
    assert est.total_force_kgf == 36.0
    assert "CNC-machined" in est.construction_review
    assert "Rotary screw-down" in est.recommended_actuation
    assert "Strongly recommended" in est.backing_plate_note
    assert len(est.warnings) == 3


@pytest.mark.parametrize(
    "kwargs",
    [
        {"pins": 0},
        {"pins": True},
        {"pins": 100, "force_per_pin_gf": 0.5},
        {"pins": 100, "pitch_mm": 0.05},
        {"pins": 100, "temp_c": 300.0},
    ],
)
def test_invalid_inputs_raise_value_error(kwargs):
    with pytest.raises(ValueError):
        estimate_socket_force(**kwargs)


def test_cli_json_and_text_modes(capsys):
    rc_json = main(["--pins", "144", "--force-gf", "30", "--pitch-mm", "0.8", "--temp-c", "25", "--json"])
    assert rc_json == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["total_force_kgf"] == 4.32

    rc_err = main(["--pins", "0"])
    assert rc_err == 2
    assert "Error:" in capsys.readouterr().err


def test_cli_subprocess_smoke():
    proc = subprocess.run(
        [sys.executable, str(KIT_DIR / "socket_force_estimator.py"), "--pins", "256", "--force-gf", "35", "--pitch-mm", "0.5", "--temp-c", "125"],
        capture_output=True,
        text=True,
        check=True,
    )
    assert "8.960 kgf" in proc.stdout
    assert "CNC-machined" in proc.stdout

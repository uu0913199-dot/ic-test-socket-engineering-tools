import json
import subprocess
import sys
from pathlib import Path

import pytest

from pcb_keepout_rfq_builder import build_keepout_and_rfq_pack, format_text_report


def test_default_bga_room_keepout_and_line():
    res = build_keepout_and_rfq_pack()
    assert res["package"] == "BGA"
    assert res["perimeter_allowance_mm"] == 16.0
    assert res["indicative_keepout_x_mm"] == 33.0
    assert res["indicative_keepout_y_mm"] == 33.0
    assert res["suggested_line"] == "CONTINUITY"
    assert len(res["checklist"]) == 4
    assert "Ball / bump map" in res["checklist"][1]


def test_chamber_burn_in_and_high_pin_count_margin():
    res = build_keepout_and_rfq_pack(
        package="QFN", pins=64, body_x_mm=9.0, body_y_mm=9.0, pitch_mm=0.5, env="chamber"
    )
    assert res["perimeter_allowance_mm"] == 20.0
    assert res["indicative_keepout_x_mm"] == 29.0
    assert res["suggested_line"] == "BURN_IN"
    assert "line=BURN_IN" in res["prefilled_rfq_url"]
    assert "package=QFN" in res["prefilled_rfq_url"]


def test_high_pin_count_or_fine_pitch_routes_to_ai_os():
    res_bga = build_keepout_and_rfq_pack(package="BGA", pins=1024, body_x_mm=35.0, body_y_mm=35.0, pitch_mm=0.8)
    assert res_bga["suggested_line"] == "AI_OPEN_SHORT"
    assert res_bga["indicative_keepout_x_mm"] == 55.0

    res_wlcsp = build_keepout_and_rfq_pack(package="WLCSP", pins=36, body_x_mm=3.0, body_y_mm=3.0, pitch_mm=0.4)
    assert res_wlcsp["suggested_line"] == "AI_OPEN_SHORT"


def test_power_and_second_source_mode():
    res = build_keepout_and_rfq_pack(
        package="TO_POWER", pins=4, body_x_mm=16.0, body_y_mm=21.0, pitch_mm=2.54, env="power", second_source=True
    )
    assert res["suggested_line"] == "POWER"
    assert res["perimeter_allowance_mm"] == 22.0
    assert res["indicative_keepout_x_mm"] == 38.0
    assert "Existing PCB footprint Gerber" in res["checklist"][3]
    text = format_text_report(res)
    assert "Second-Source Match: Yes" in text


@pytest.mark.parametrize(
    "kwargs",
    [
        {"package": "UNKNOWN"},
        {"pins": 1},
        {"pins": 10001},
        {"body_x_mm": 0.5},
        {"body_y_mm": 125.0},
        {"pitch_mm": 0.15},
        {"env": "cryogenic"},
    ],
)
def test_invalid_inputs_raise_value_error(kwargs):
    with pytest.raises(ValueError):
        build_keepout_and_rfq_pack(**kwargs)


def test_cli_json_and_out_file(tmp_path):
    script = Path(__file__).with_name("pcb_keepout_rfq_builder.py")
    out_file = tmp_path / "brief.json"
    proc = subprocess.run(
        [
            sys.executable,
            str(script),
            "--package",
            "QFN",
            "--pins",
            "64",
            "--body-x",
            "9",
            "--body-y",
            "9",
            "--pitch-mm",
            "0.5",
            "--env",
            "chamber",
            "--json",
            "--out",
            str(out_file),
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    data = json.loads(proc.stdout)
    assert data["indicative_keepout_x_mm"] == 29.0
    assert data["suggested_line"] == "BURN_IN"
    assert json.loads(out_file.read_text(encoding="utf-8")) == data

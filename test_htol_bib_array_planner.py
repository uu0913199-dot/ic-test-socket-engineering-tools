"""Unit tests for htol_bib_array_planner (PyPI v1.7.0, unittest + pytest compatible)."""
from __future__ import annotations

import io
import json
import unittest
from contextlib import redirect_stderr, redirect_stdout

from htol_bib_array_planner import main, plan_htol_bib_array


class TestHtolBibArrayPlanner(unittest.TestCase):
    def test_default_150c_bib_array_capacity_and_materials(self):
        res = plan_htol_bib_array(
            board_usable_x_mm=380.0,
            board_usable_y_mm=260.0,
            socket_keepout_x_mm=28.0,
            socket_keepout_y_mm=28.0,
            aisle_clearance_mm=6.0,
            pins_per_dut=64,
            force_gf_per_pin=25.0,
            idd_per_dut_a=1.2,
            vdd_v=3.3,
            ambient_c=150.0,
        )
        self.assertEqual(res.cols, 11)
        self.assertEqual(res.rows, 7)
        self.assertEqual(res.max_sites, 77)
        self.assertEqual(res.total_active_contacts, 4928)
        self.assertAlmostEqual(res.total_board_force_kgf, 123.2, places=2)
        self.assertAlmostEqual(res.total_bus_current_a, 92.4, places=2)
        self.assertAlmostEqual(res.total_thermal_power_w, 304.9, places=1)
        self.assertIn("PEEK 450G", res.housing_material_guidance)
        self.assertIn("Torlon 4203", res.housing_material_guidance)
        self.assertIn("BeCu or CoNiCr", res.spring_alloy_guidance)
        self.assertIn("music-wire", res.spring_alloy_guidance)

    def test_exact_single_socket_fencepost_fit(self):
        res = plan_htol_bib_array(
            board_usable_x_mm=28.0,
            board_usable_y_mm=28.0,
            socket_keepout_x_mm=28.0,
            socket_keepout_y_mm=28.0,
            aisle_clearance_mm=8.0,
            pins_per_dut=32,
        )
        self.assertEqual(res.cols, 1)
        self.assertEqual(res.rows, 1)
        self.assertEqual(res.max_sites, 1)
        self.assertAlmostEqual(res.area_utilization_pct, 100.0, places=2)

    def test_temperature_zones_from_ambient_to_200c(self):
        res_200 = plan_htol_bib_array(ambient_c=200.0)
        self.assertIn("CoNiCr", res_200.spring_alloy_guidance)
        self.assertIn("Polyimide", res_200.bib_substrate_and_frame_guidance)
        self.assertTrue(any("Extreme chamber ambient" in w for w in res_200.warnings))

        res_105 = plan_htol_bib_array(ambient_c=105.0)
        self.assertIn("Ultem", res_105.housing_material_guidance)

        res_25 = plan_htol_bib_array(ambient_c=25.0)
        self.assertIn("Standard FR4", res_25.bib_substrate_and_frame_guidance)

    def test_high_board_clamp_load_and_tight_aisle_warnings(self):
        res = plan_htol_bib_array(
            board_usable_x_mm=400.0,
            board_usable_y_mm=300.0,
            socket_keepout_x_mm=32.0,
            socket_keepout_y_mm=32.0,
            aisle_clearance_mm=3.5,
            pins_per_dut=144,
            force_gf_per_pin=28.0,
        )
        self.assertGreater(res.total_board_force_kgf, 150.0)
        self.assertTrue(any("Cumulative spring reaction" in w for w in res.warnings))
        self.assertTrue(any("aisle clearance" in w for w in res.warnings))

    def test_cli_json_and_human_output(self):
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = main(
                [
                    "--board-usable-x-mm",
                    "380",
                    "--board-usable-y-mm",
                    "260",
                    "--socket-keepout-x-mm",
                    "42",
                    "--socket-keepout-y-mm",
                    "42",
                    "--aisle-clearance-mm",
                    "8",
                    "--pins-per-dut",
                    "292",
                    "--force-gf-per-pin",
                    "25",
                    "--idd-per-dut-a",
                    "1.8",
                    "--vdd-v",
                    "1.2",
                    "--ambient-c",
                    "150",
                    "--json",
                ]
            )
        self.assertEqual(rc, 0)
        payload = json.loads(buf.getvalue())
        self.assertEqual(payload["cols"], 7)
        self.assertEqual(payload["rows"], 5)
        self.assertEqual(payload["max_sites"], 35)
        self.assertAlmostEqual(payload["total_board_force_kgf"], 255.5, places=1)

        txt_buf = io.StringIO()
        with redirect_stdout(txt_buf):
            rc_txt = main(["--ambient-c", "150"])
        self.assertEqual(rc_txt, 0)
        self.assertIn("Multi-Site HTOL Burn-In Board (BIB) Socket Array & Bus Planner", txt_buf.getvalue())

    def test_invalid_inputs_raise_and_cli_returns_2(self):
        with self.assertRaises(ValueError):
            plan_htol_bib_array(board_usable_x_mm=30.0, socket_keepout_x_mm=40.0)
        with self.assertRaises(ValueError):
            plan_htol_bib_array(pins_per_dut=False)  # type: ignore[arg-type]
        with self.assertRaises(ValueError):
            plan_htol_bib_array(idd_per_dut_a=-0.5)
        with self.assertRaises(ValueError):
            plan_htol_bib_array(ambient_c=350.0)

        err = io.StringIO()
        with redirect_stderr(err):
            rc = main(["--socket-keepout-x-mm", "500", "--board-usable-x-mm", "380"])
        self.assertEqual(rc, 2)
        self.assertIn("Error:", err.getvalue())


if __name__ == "__main__":
    unittest.main()

"""Unit tests for bga_stiffener_bow_calc (PyPI v1.7.0, unittest + pytest compatible)."""
from __future__ import annotations

import io
import json
import unittest
from contextlib import redirect_stderr, redirect_stdout

from bga_stiffener_bow_calc import evaluate_bga_stiffener_bow, main


class TestBgaStiffenerBowCalc(unittest.TestCase):
    def test_620_ball_bga_with_4mm_sus304_stiffener_passes(self):
        res = evaluate_bga_stiffener_bow(
            pin_count=620,
            force_gf_per_pin=28.0,
            span_mm=48.0,
            pcb_thickness_mm=1.6,
            pcb_width_mm=54.0,
            pcb_modulus_gpa=18.0,
            stiffener_thickness_mm=4.0,
            stiffener_modulus_gpa=193.0,
            working_travel_mm=0.45,
        )
        self.assertAlmostEqual(res.total_force_kgf, 17.36, places=2)
        self.assertGreater(res.total_force_n, 170.0)
        self.assertEqual(res.unbacked_risk_level, "HIGH_OPEN_RISK — ADD >=4mm SUS304 BACKING STIFFENER")
        self.assertEqual(res.risk_level, "PASS")
        self.assertGreater(res.stiffening_factor, 150.0)
        self.assertLess(res.stiffened_bow_mm, 0.005)
        self.assertLess(res.stiffened_travel_loss_pct, 1.0)
        self.assertGreaterEqual(res.recommended_min_stiffener_mm, 4.0)

    def test_unbacked_1_6mm_fr4_flags_high_open_risk(self):
        res = evaluate_bga_stiffener_bow(
            pin_count=620,
            force_gf_per_pin=28.0,
            span_mm=48.0,
            pcb_thickness_mm=1.6,
            stiffener_thickness_mm=0.0,
            working_travel_mm=0.45,
        )
        self.assertEqual(res.stiffening_factor, 1.0)
        self.assertEqual(res.stiffened_bow_mm, res.unbacked_fr4_bow_mm)
        self.assertEqual(res.risk_level, "HIGH_OPEN_RISK — ADD >=4mm SUS304 BACKING STIFFENER")
        self.assertGreater(res.stiffened_travel_loss_pct, 25.0)
        self.assertTrue(any("Unbacked" in w for w in res.warnings))

    def test_unbacked_2_4mm_fr4_is_marginal(self):
        res = evaluate_bga_stiffener_bow(
            pin_count=620,
            force_gf_per_pin=28.0,
            span_mm=48.0,
            pcb_thickness_mm=2.4,
            stiffener_thickness_mm=0.0,
            working_travel_mm=0.45,
        )
        self.assertEqual(res.risk_level, "MARGINAL")
        self.assertGreaterEqual(res.stiffened_travel_loss_pct, 10.0)
        self.assertLess(res.stiffened_travel_loss_pct, 25.0)

    def test_small_low_pin_package_passes_unbacked(self):
        res = evaluate_bga_stiffener_bow(
            pin_count=48,
            force_gf_per_pin=25.0,
            span_mm=24.0,
            pcb_thickness_mm=1.6,
            pcb_width_mm=30.0,
            stiffener_thickness_mm=0.0,
            working_travel_mm=0.45,
        )
        self.assertEqual(res.risk_level, "PASS")
        self.assertEqual(res.recommended_min_stiffener_mm, 0.0)

    def test_thin_stiffener_warns_thread_engagement(self):
        res = evaluate_bga_stiffener_bow(
            pin_count=900,
            force_gf_per_pin=25.0,
            span_mm=55.0,
            pcb_thickness_mm=1.6,
            stiffener_thickness_mm=2.0,
        )
        self.assertTrue(any("thread engagement" in w for w in res.warnings))

    def test_cli_json_and_human_output(self):
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = main(
                [
                    "--pin-count",
                    "620",
                    "--force-gf-per-pin",
                    "30.0",
                    "--span-mm",
                    "48.0",
                    "--pcb-thickness-mm",
                    "1.6",
                    "--stiffener-thickness-mm",
                    "4.0",
                    "--working-travel-mm",
                    "0.35",
                    "--json",
                ]
            )
        self.assertEqual(rc, 0)
        payload = json.loads(buf.getvalue())
        self.assertEqual(payload["pin_count"], 620)
        self.assertEqual(payload["risk_level"], "PASS")
        self.assertGreater(payload["stiffening_factor"], 100.0)

        txt_buf = io.StringIO()
        with redirect_stdout(txt_buf):
            rc_txt = main(["--pin-count", "620", "--stiffener-thickness-mm", "0"])
        self.assertEqual(rc_txt, 0)
        self.assertIn("HIGH_OPEN_RISK — ADD >=4mm SUS304 BACKING STIFFENER", txt_buf.getvalue())

    def test_invalid_inputs_raise_and_cli_returns_2(self):
        with self.assertRaises(ValueError):
            evaluate_bga_stiffener_bow(pin_count=True)  # type: ignore[arg-type]
        with self.assertRaises(ValueError):
            evaluate_bga_stiffener_bow(pin_count=2)
        with self.assertRaises(ValueError):
            evaluate_bga_stiffener_bow(stiffener_thickness_mm=-1.0)
        with self.assertRaises(ValueError):
            evaluate_bga_stiffener_bow(working_travel_mm=0.01)

        err = io.StringIO()
        with redirect_stderr(err):
            rc = main(["--pin-count", "0"])
        self.assertEqual(rc, 2)
        self.assertIn("Error:", err.getvalue())


if __name__ == "__main__":
    unittest.main()

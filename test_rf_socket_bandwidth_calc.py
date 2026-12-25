"""Unit tests for rf_socket_bandwidth_calc (PyPI v1.6.0, unittest + pytest compatible)."""
from __future__ import annotations

import io
import json
import unittest
from contextlib import redirect_stderr, redirect_stdout

from rf_socket_bandwidth_calc import evaluate_rf_socket, main


class TestRfSocketBandwidthCalc(unittest.TestCase):
    def test_sub_ghz_auto_selects_standard_probe(self):
        res = evaluate_rf_socket(freq_ghz=2.4, pitch_mm=0.50)
        self.assertEqual(res.selected_contact_type, "standard_probe")
        self.assertEqual(res.status, "PASS_LOW_LOSS")
        self.assertLessEqual(res.insertion_loss_db_at_target, 1.0)
        self.assertGreaterEqual(res.return_loss_db_at_target, 12.0)
        self.assertGreater(res.bandwidth_3db_ghz, res.bandwidth_1db_ghz)
        self.assertGreaterEqual(res.bandwidth_1db_ghz, 2.4)

    def test_mid_band_auto_upgrades_to_short_barrel_or_elastomer(self):
        res = evaluate_rf_socket(freq_ghz=8.0, pitch_mm=0.50)
        self.assertIn(res.selected_contact_type, ("short_barrel_probe", "elastomer"))
        self.assertEqual(res.status, "PASS_LOW_LOSS")
        self.assertLess(res.est_inductance_nh, 1.5)

    def test_mmwave_36ghz_auto_selects_coaxial_shielded(self):
        res = evaluate_rf_socket(freq_ghz=36.0, pitch_mm=0.80)
        self.assertEqual(res.selected_contact_type, "coaxial_shielded")
        self.assertGreaterEqual(res.bandwidth_1db_ghz, 25.0)
        self.assertLess(res.insertion_loss_db_at_target, 1.5)

    def test_standard_probe_at_20ghz_flags_upgrade(self):
        res = evaluate_rf_socket(freq_ghz=20.0, contact_type="standard_probe", pitch_mm=0.80)
        self.assertIn(res.status, ("MARGINAL_DEEMBED_REQUIRED", "UPGRADE_ARCHITECTURE_RECOMMENDED"))
        self.assertGreaterEqual(len(res.warnings), 1)

    def test_pam4_112g_derives_nyquist_knee(self):
        res = evaluate_rf_socket(datarate_gbps=112.0, modulation="pam4", pitch_mm=0.80)
        self.assertAlmostEqual(res.target_freq_ghz, 42.0)
        self.assertEqual(res.modulation, "PAM4")
        self.assertEqual(res.selected_contact_type, "coaxial_shielded")

    def test_cli_json_output(self):
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = main(["--freq-ghz", "12", "--pitch-mm", "0.5", "--json"])
        self.assertEqual(rc, 0)
        payload = json.loads(buf.getvalue())
        self.assertEqual(payload["target_freq_ghz"], 12.0)
        self.assertGreater(payload["bandwidth_1db_ghz"], 0)
        self.assertEqual(len(payload["rfq_checklist"]), 6)

    def test_cli_invalid_input_returns_2(self):
        err = io.StringIO()
        with redirect_stderr(err):
            rc = main(["--freq-ghz", "-5"])
        self.assertEqual(rc, 2)
        self.assertIn("Error:", err.getvalue())


if __name__ == "__main__":
    unittest.main()

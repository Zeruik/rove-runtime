# SPDX-License-Identifier: MIT
"""Deterministic panel grant tests. All times are synthetic nanoseconds."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from panel_contract import Grant, AGE


class PanelContract(unittest.TestCase):
    def active(self):
        g = Grant()
        self.assertEqual((g.state, g.generation), ("closed", 0))
        self.assertTrue(g.open(1, 100))
        self.assertEqual((g.state, g.generation), ("active", 1))
        return g

    def test_floor_and_deadline(self):
        self.assertEqual(AGE, 45_000_001)
        g = self.active()
        self.assertEqual(g.check(1, "t", 1, 100, 100 + AGE, 100, 100), "accept")
        self.assertEqual(g.check(1, "h", 1, 101, 101 + AGE, 101, 100 + AGE), "accept")
        for stamp, lower, upper in ((99, 110, 120),
                                    (100, 100 + AGE, 100 + AGE),
                                    (100, 101 + AGE, 102 + AGE)):
            with self.subTest(stamp=stamp, lower=lower, upper=upper):
                self.assertNotEqual(
                    self.active().check(1, "t", 1, stamp, stamp + AGE, lower, upper),
                    "accept")
        for offset in (-1, 1):
            with self.subTest(offset=offset):
                self.assertNotEqual(
                    self.active().check(1, "h", 1, 100, 100 + AGE + offset, 110, 120),
                    "accept")

    def test_live_only(self):
        for topic, seq, kind in (("x", 1, "live"), ("t", 1, "history"),
                                 ("h", 1, "hint"), ("t", 1, "correction"),
                                 ("h", 1, "prediction"), ("t", 0, "live")):
            with self.subTest(topic=topic, seq=seq, kind=kind):
                self.assertNotEqual(
                    self.active().check(1, topic, seq, 100, 100 + AGE, 110, 120, kind),
                    "accept")

    def test_topic_watermarks_survive_reconnect(self):
        for generation in (1, 2):
            for duplicate in (6, 7):
                with self.subTest(generation=generation, duplicate=duplicate):
                    g = self.active()
                    self.assertEqual(g.check(1, "t", 7, 100, 100 + AGE, 110, 120), "accept")
                    self.assertEqual(g.check(1, "h", 1, 130, 130 + AGE, 140, 150), "accept")
                    if generation == 2:
                        g.drop()
                        self.assertTrue(g.open(2, 200))
                    self.assertNotEqual(
                        g.check(generation, "t", duplicate, 210, 210 + AGE, 220, 230), "accept")

    def test_drop_and_late_old_generation(self):
        g = self.active()
        self.assertEqual(g.check(1, "t", 1, 100, 100 + AGE, 110, 120), "accept")
        g.drop()
        self.assertEqual(g.state, "revoked")
        self.assertNotEqual(g.check(1, "t", 2, 130, 130 + AGE, 140, 150), "accept")
        self.assertFalse(g.open(1, 200))
        self.assertFalse(g.open(2, 119))
        self.assertTrue(g.open(2, 200))
        # A delayed prior session must not corrupt the current clock or sequence.
        for stamp in (100, 1000):
            self.assertNotEqual(g.check(1, "t", 999, stamp, stamp + AGE, stamp, stamp), "accept")
            self.assertEqual((g.state, g.generation), ("active", 2))
        self.assertEqual(g.check(2, "t", 2, 200, 200 + AGE, 210, 220), "accept")
        g.drop()
        self.assertFalse(g.open(1, 300))

    def test_reconnect_rejects_pregrant_capture(self):
        g = self.active()
        g.drop()
        self.assertTrue(g.open(2, 200))
        self.assertNotEqual(g.check(2, "h", 1, 199, 199 + AGE, 210, 220), "accept")

    def require_unknown(self, g):
        self.assertEqual(g.state, "unknown")
        t = 3 * AGE
        self.assertNotEqual(g.check(1, "h", 2, t, t + AGE, t, t), "accept")
        self.assertFalse(g.open(1, t + 1))
        self.assertEqual(g.state, "unknown")
        self.assertTrue(g.open(2, t + 2))
        self.assertEqual(g.check(2, "h", 3, t + 2, t + 2 + AGE, t + 3, t + 4), "accept")

    def test_ambiguous_clock_requires_new_grant(self):
        for lower, upper in ((100 + AGE - 1, 100 + AGE), (99, 101), (119, 118)):
            with self.subTest(lower=lower, upper=upper):
                g = self.active()
                self.assertNotEqual(g.check(1, "t", 1, 100, 100 + AGE, lower, upper), "accept")
                self.require_unknown(g)

    def test_future_capture_without_clock_rollback(self):
        for upper in (110, 120):
            with self.subTest(upper=upper):
                g = self.active()
                self.assertNotEqual(g.check(1, "t", 1, 115, 115 + AGE, 110, upper), "accept")
                self.require_unknown(g)

    def test_expired_sequence_cannot_be_relabelled(self):
        g = self.active()
        t = 100 + AGE
        self.assertNotEqual(g.check(1, "t", 7, 100, t, t, t), "accept")
        self.assertNotEqual(g.check(1, "t", 7, t, t + AGE, t, t), "accept")
        self.assertEqual(g.check(1, "t", 8, t, t + AGE, t, t), "accept")

    def test_rollback_across_topics(self):
        for lower, upper in ((130, 140), (199, 221), (201, 219)):
            with self.subTest(lower=lower, upper=upper):
                g = self.active()
                self.assertEqual(g.check(1, "t", 1, 100, 100 + AGE, 200, 220), "accept")
                self.assertNotEqual(g.check(1, "h", 1, 110, 110 + AGE, lower, upper), "accept")
                self.require_unknown(g)

    def test_mapping(self):
        for lo, hi in [(201,201), (199,199), (150,150+AGE), (201,199)]:
            g = self.active()
            self.assertEqual(g.validate_mapping(200,lo,hi), "unknown")
            self.require_unknown(g)

    def test_fault(self):
        g = self.active()
        g.fault()
        self.require_unknown(g)


if __name__ == "__main__":
    unittest.main()

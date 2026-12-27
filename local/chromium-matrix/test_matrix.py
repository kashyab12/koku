"""Synthetic screenshots verify the independent audit's failure cases."""
import unittest
from unittest.mock import Mock, patch
import matrix
from PIL import Image, ImageDraw
from matrix import inspect, actions


class TestPixels(unittest.TestCase):
    def setUp(self):
        self.image = Image.new("RGB", (960, 640), "white")
        self.draw = ImageDraw.Draw(self.image)
        self.draw.rectangle((0, 0, 303, 380), "#166958")
        self.draw.point((14, 24), "#f8bd32")
        for i, label in enumerate(("A", "B", "", "A", "xA", "B")):
            self.field(16, 16+i*56, label)

    def field(self, x, y, value):
        self.draw.rectangle((x, y, x+255, y+43), "white")
        self.draw.text((x+4, y+4), value, fill="black")

    def test_decoy(self):
        self.assertEqual(inspect(self.image), ["initial", "intact", "closed"])
        self.field(16, 16, "xA")
        self.assertEqual(inspect(self.image), ["edited", "intact", "closed"])
        self.field(16, 72, "xB")
        self.assertEqual(inspect(self.image)[1], "changed")

    def test_postconditions_are_new_and_chain(self):
        current = "A4172"
        for _, before, after, _ in actions(current):
            self.assertEqual(before, current)
            self.assertNotEqual(before, after)
            current = after
        self.assertEqual(current, "xA4172")

    def test_missing_focus(self):
        self.draw.point((14, 24), "black")
        self.assertEqual(inspect(self.image)[-1], "unexpected focus")

    def test_wrong_key(self):
        self.field(16, 16, "Ax")
        self.assertEqual(inspect(self.image)[0], "other")

    def test_missing_references(self):
        self.field(16, 16+4*56, "A")
        with self.assertRaises(ValueError):
            inspect(self.image)

    def test_modal(self):
        self.draw.rectangle((400, 0, 703, 240), "#793281")
        self.draw.point((414, 48), "#f8bd32")
        for i, value in enumerate(("memo", "memo", "ymemo")):
            self.field(416, 40+i*56, value)
        self.assertEqual(inspect(self.image)[2], "memo")
        self.field(416, 40, "ymemo")
        self.assertEqual(inspect(self.image)[2], "ymemo")


class TestDelivery(unittest.TestCase):
    def test_key_dispatch(self):
        driver = Mock(generation=17)
        client = Mock()
        client.condition.side_effect = lambda *parts: parts
        with patch.multiple(matrix, create=True, client=client, h=Mock(),
                            require=lambda ok, message: self.assertTrue(ok, message)):
            for chord, before, after, _ in actions("A4172"):
                matrix.send_key(driver, chord, before, after)
                client.step.assert_called_with(17, 6, ("focused-textbox", "Reference", before),
                                               ("focused-textbox", "Reference", after), value=chord)
            self.assertEqual(driver.worker.run.call_count, 4)
            driver.worker = None
            matrix.send_key(driver, "x", "A4172", "xA4172")
            driver.key.assert_called_once_with("x", None)


class TestSummary(unittest.TestCase):
    def test_failure_costs_are_not_speedups(self):
        from check import ORDER, summary
        rows = [dict(arm=a, app=b, seed=c, passed=False, workflow_us=1)
                for a, b, c in ORDER]
        self.assertEqual(summary(rows)["chromium"], {"cua": 0, "mako": 0})
        with self.assertRaises(ValueError):
            summary(rows[:-1])
        rows[0].update(passed=True, audits=[])
        with self.assertRaises(ValueError):
            summary(rows)


if __name__ == "__main__":
    unittest.main()

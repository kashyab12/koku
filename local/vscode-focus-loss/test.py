import runpy
import unittest
from unittest.mock import Mock, patch

import loss
import large

Pin = runpy.run_path("local/vscode-large-save/test.py")["Pin"]


class Fault(Pin):
    @classmethod
    def setUpClass(cls):
        with patch.object(large, "stage", loss.stage):
            # Preserve the original stager underneath the fixture.
            super().setUpClass()

    def setUp(self):
        super().setUp()
        self.t.row.update(profile="control", omissions=0)
        self.t.active = Mock(return_value="● " + self.t.target_name)

    def test_once(self):
        self.t.row.update(profile="once")
        self.assertTrue(self.audit([self.node], [self.node]))
        self.assertEqual(self.t.row["scans"], [0, 1])

    def test_exhaust(self):
        self.t.row.update(profile="exhaust")
        self.assertFalse(self.audit(*[[self.node]] * 4))
        self.assertEqual(self.t.row["scans"], [0, 0, 0])

    def test_never_hide_competitor(self):
        self.t.row.update(profile="once")
        self.assertFalse(self.audit([self.node, Mock()], [self.node]))
        self.assertEqual(self.t.row["omissions"], 0)

    def test_transfer(self):
        self.t.row.update(profile="transfer")
        def move(pid):
            self.node.get_state_set.return_value.contains.return_value = False
        with patch.object(self.t, "transfer", side_effect=move) as move_once:
            self.assertFalse(self.audit([self.node], [self.node]))
            move_once.assert_called_once_with(1)
        self.assertEqual(self.t.row["veto"], "dirty pin")
        self.assertEqual(self.t.focused_nodes.call_count, 1)


if __name__ == "__main__":
    unittest.main(defaultTest="Fault")

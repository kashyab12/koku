import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

import large


class Pin(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        root = Path(tmp.name)
        subprocess.run(["sh", "-n"], input=large.stage(root).encode(), check=True)
        sys.path.insert(0, str(root / "local/desktop-matrix"))
        import tasks
        cls.t = tasks

    def setUp(self):
        t = self.t
        t.target_name, _, text = t.fixture("ledger")
        t.first_line = text.partition("\n")[0]
        self.enterContext(patch.dict(os.environ, t.pages(text)))
        t.row = dict(calls=["x"], audits=[], rss_start_kib=1)
        t.GLib = Mock(Error=OSError)
        t.Atspi = Mock()
        t.candidate = True
        t.pinned = self.node = Mock()
        self.node.get_name.return_value = t.target_name
        self.node.get_process_id.return_value = 1
        self.page = os.environ["HOLDOUT_DIRTY"]
        self.node.get_text.side_effect = lambda start, end: self.page if end == -1 else self.page[:end]
        self.node.get_state_set.return_value.contains.return_value = True
        t.focused_nodes = Mock()

    def audit(self, *scans):
        self.t.focused_nodes.side_effect = scans
        return self.t.editor_focus(1, "x"+self.t.first_line)

    def test_recovery_requires_full_scan(self):
        self.assertTrue(self.audit([], [self.node]))
        self.assertEqual(self.t.row["scans"], [0, 1])
        self.assertEqual(self.t.row["focus"], [[1, True]])

    def test_zero_bound(self):
        self.assertFalse(self.audit([], [], [], [self.node]))
        self.assertEqual(self.t.focused_nodes.call_count, 3)

    def test_competing(self):
        self.assertFalse(self.audit([], [self.node, Mock()], [self.node]))
        self.assertEqual(self.t.focused_nodes.call_count, 2)

    def test_identical_decoy(self):
        from copy import deepcopy
        self.assertFalse(self.audit([deepcopy(self.node)], [self.node]))
        self.assertEqual(self.t.focused_nodes.call_count, 1)

    def test_changed_page(self):
        self.page = self.page[:-1]
        self.assertFalse(self.audit([self.node]))
        self.t.focused_nodes.assert_not_called()

    def test_hidden(self):
        self.node.get_state_set.return_value.contains.return_value = False
        self.assertFalse(self.audit([self.node]))

    def test_no_rescan_before_save(self):
        self.t.row["audits"] = ["x"]
        self.assertFalse(self.audit([], [self.node]))
        self.assertEqual(self.t.focused_nodes.call_count, 1)

    def test_missing_child_consumes_slot(self):
        self.assertFalse(self.audit(self.t.MissingChild(), [], [], [self.node]))
        self.assertEqual(self.t.focused_nodes.call_count, 3)


if __name__ == "__main__":
    unittest.main()

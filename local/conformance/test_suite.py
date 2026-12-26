"""Run with PYTHONPATH=engine python3 local/conformance/test_suite.py."""
import json
import unittest
from unittest.mock import Mock

from suite import BoundWindow


class TransportTest(unittest.TestCase):
    def setUp(self):
        self.worker = Mock(binding=7)
        self.nodes = [{"role": "button", "name": "Increment"},
                      {"role": "label", "name": "Count: 0"}]
        self.window = BoundWindow(self.worker, 10)

    def call(self, name, **args):
        return self.window.request("tools/call", {"name": name, "arguments": args}, 1)

    def read(self, serial):
        self.worker.call.return_value = Mock(status=1, generation=42, id=serial,
                                             data=json.dumps(self.nodes))
        self.call("get_window_state", pid=10, window_id=7)

    def test_wrong_scope(self):
        self.read(1)
        with self.assertRaises(RuntimeError):
            self.call("click", pid=11, element_token="1:0")
        self.worker.run.assert_not_called()

    def test_ambiguous(self):
        self.nodes.append(self.nodes[0])
        self.read(1)
        with self.assertRaises(RuntimeError):
            self.call("click", element_token="1:0")
        self.worker.run.assert_not_called()

    def test_invalidated_by_read(self):
        self.read(1)
        self.read(2)
        self.assertTrue(self.call("click", element_token="1:0")["result"]["isError"])
        self.worker.run.assert_not_called()

    def test_no_replay_after_lost_reply(self):
        self.read(1)
        self.worker.run.side_effect = EOFError()
        with self.assertRaises(EOFError):
            self.call("click", element_token="1:0")
        self.assertTrue(self.call("click", element_token="1:0")["result"]["isError"])
        self.worker.run.assert_called_once()


if __name__ == "__main__":
    unittest.main()

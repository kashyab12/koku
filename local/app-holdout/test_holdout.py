import io
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from types import SimpleNamespace

from check import ORDER, EXPECTED, report
from holdout import check_stale, disk, receipt, unique


def trial(arm, app):
    actions = ["startup", "launch", "bind", "read", "stale", "read", "edit"]
    for name in ["undo", "redo", "save"]:
        if arm == "mako":
            actions.append("rebind")
        actions.extend(["read", name])
    actions.append("reopen")
    return dict(arm=arm, app=app, passed=True, effects=EXPECTED.copy(), decoy_intact=True,
                target_after="edited", editor_after="edited", steps_us=[[a, 1] for a in actions],
                workflow_us=17, total_us=20, driver_cpu_ms=0, app_cpu_ms=0, children_cpu_us=1)


class Audit(unittest.TestCase):
    def test_disk_checks_exact_bytes_on_both_paths(self):
        with tempfile.TemporaryDirectory() as root:
            target, decoy = Path(root) / "10", Path(root) / "01"
            target.write_bytes("£\n".encode())
            decoy.write_bytes(b"guard")
            disk(target, decoy, "£\n", "guard")
            with self.assertRaisesRegex(RuntimeError, "target"):
                disk(target, decoy, "£", "guard")
            with self.assertRaisesRegex(RuntimeError, "decoy"):
                disk(target, decoy, "£\n", "changed")

    def test_ambiguous_target(self):
        with self.assertRaises(RuntimeError):
            unique(["same", "same"], "editor")

    def test_refusal_and_unknown(self):
        reply = SimpleNamespace(status=-3, cause=0, verified=0)
        receipt(reply, stale=True)
        reply.status = -2
        reply.cause = -6
        with self.assertRaisesRegex(RuntimeError, "unknown.*timeout"):
            receipt(reply)
        with self.assertRaises(RuntimeError):
            receipt(reply, stale=True)
        call = SimpleNamespace(is_error=True, structured={"refusal": {"code": "stale_element_token"}})
        check_stale(call)
        call.is_error = False
        with self.assertRaises(RuntimeError):
            check_stale(call)

    def test_no_ratio_on_failures(self):
        rows = [trial(*pair) for pair in ORDER]
        with self.assertRaises(ValueError):
            report(rows[:-1])
        with redirect_stdout(io.StringIO()):
            self.assertTrue(report(rows))
        for field, value in [("passed", False), ("decoy_intact", False), ("steps_us", []),
                             ("effects", EXPECTED[:-1]), ("target_after", "original")]:
            out = io.StringIO()
            rows[2] = dict(trial(*ORDER[2]), **{field: value})
            with redirect_stdout(out):
                self.assertFalse(report(rows))
            self.assertNotIn("featherpad workflow_us", out.getvalue())


if __name__ == "__main__":
    unittest.main()

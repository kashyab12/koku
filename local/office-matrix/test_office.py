import contextlib
import io
import hashlib
from unittest.mock import patch
from types import SimpleNamespace
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1] / "app-holdout"))

import check
import office
import holdout


class Contract(unittest.TestCase):
    def test_exact_crop(self):
        frame = SimpleNamespace(width=3, height=2, status=1, data=bytes(range(24)))
        rect = SimpleNamespace(x=1, y=0, width=1, height=2)
        def require(value, message):
            if not value:
                raise RuntimeError(message)
        with patch.object(office, "require", require, create=True):
            self.assertEqual(office.digest(frame, rect),
                             hashlib.sha256(frame.data[4:8] + frame.data[16:20]).hexdigest())
            rect.x = 3
            with self.assertRaisesRegex(RuntimeError, "outside"):
                office.digest(frame, rect)
            frame.status = -3
            with self.assertRaisesRegex(RuntimeError, "invalid"):
                office.digest(frame, rect)

    def test_documents(self):
        with tempfile.TemporaryDirectory() as tmp:
            for suffix in (".fodt", ".txt"):
                path = Path(tmp) / ("test" + suffix)
                data = office.document(path, "xorder 846")
                path.write_bytes(data)
                self.assertTrue(office.saved(path, "xorder 846"))
                self.assertFalse(office.saved(path, "order 846"))
                path.write_bytes(data[:-1])
                self.assertFalse(office.saved(path, "xorder 846"))
                if suffix == ".fodt":
                    styled = data.replace(b"xorder", b"<text:span>x</text:span>order")
                    path.write_bytes(styled)
                    self.assertTrue(office.saved(path, "xorder 846"))
                    for bad in [styled.replace(b"span", b"field"),
                                styled.replace(b">x<", b">y<"),
                                styled.replace(b"order", b"guard")]:
                        path.write_bytes(bad)
                        self.assertFalse(office.saved(path, "xorder 846"))
                    for extra in [b"<text:p/>", b"<text:p>guard</text:p>"]:
                        path.write_bytes(data.replace(b"</office:text>", extra + b"</office:text>"))
                        self.assertFalse(office.saved(path, "xorder 846"))

    def test_save_timeout_is_never_success(self):
        reply = SimpleNamespace(status=-2, cause=-6, verified=0)
        with self.assertRaisesRegex(RuntimeError, "unknown, cause timeout"):
            holdout.receipt(reply)
        with self.assertRaisesRegex(RuntimeError, "unknown, cause timeout"):
            holdout.receipt(reply, stale=True)

    def test_ratios(self):
        def trial(arm, app):
            return dict(app=app, arm=arm, passed=True, effects=check.ACTIONS + ["reopen"],
                        observations=[dict(text_visible=True, nodes=6) for _ in check.ACTIONS],
                        steps_us=[[name, 10] for name in check.STEPS], total_us=2000,
                        workflow_us=1000, target_after="edited", decoy_intact=True)
        rows = [trial(*pair) for pair in check.ORDER]
        with self.assertRaises(ValueError):
            check.report(rows[:-1])
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertTrue(check.report(rows))
        writer = [r for r in rows if r["app"] == "writer"]
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertTrue(check.report(writer, ("writer",)))
        with self.assertRaises(ValueError):
            check.report(writer)
        with self.assertRaises(ValueError):
            check.report(writer[:-1], ("writer",))
        for change in (dict(passed=False), dict(error="unknown"), dict(effects=check.ACTIONS),
                       dict(decoy_intact=False), dict(target_after="original"),
                       dict(steps_us=[]), dict(observations=[]), dict(workflow_us=0), dict(total_us=999)):
            with self.subTest(change=change), contextlib.redirect_stdout(io.StringIO()) as out:
                self.assertFalse(check.report([dict(rows[0], **change)] + rows[1:] + rows))
                self.assertNotIn("writer workflow_us median", out.getvalue())
                self.assertNotIn("writer total_us median", out.getvalue())


if __name__ == "__main__":
    unittest.main()

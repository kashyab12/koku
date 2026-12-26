import io
import unittest
from pathlib import Path

from report import parse, quantile


class Evidence(unittest.TestCase):
    def test_nearest_rank(self):
        self.assertEqual(quantile(range(1, 49), .95), 46)

    def test_complete(self):
        for name in ("apple", "amd", "textures", "amd-driver"):
            with Path(__file__).with_name(name+".csv").open() as f:
                groups = parse(f)
            self.assertEqual(len(groups), 16)
            self.assertTrue(all(len(pairs) == (48 if key[0] == "warm" else 2)
                                for key, pairs in groups.items()))

    def test_reject_wrong_or_missing_evidence(self):
        data = Path(__file__).with_name("apple.csv").read_text()
        lines = data.splitlines(keepends=True)
        for bad in ("".join(lines[:-1]), data+lines[1], data.replace(",ok", ",failed", 1),
                    data.replace(",204,ok", ",203,ok", 1)):
            with self.assertRaises((ValueError, KeyError)):
                parse(io.StringIO(bad))


if __name__ == "__main__":
    unittest.main()

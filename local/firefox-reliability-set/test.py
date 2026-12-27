import unittest
from check import check_guest
from plan import KEYS, STATES, schedule


class Evidence(unittest.TestCase):
    def setUp(self):
        self.rows = []
        self.trace = ""
        for arm, seed in schedule(0):
            steps = ["startup", "launch", "initial", "bind"]
            for key in KEYS:
                steps.extend(["read", key, "audit"])
            self.rows.append(dict(app="firefox", arm=arm, seed=seed, stage="audit",
                                  bound=True, passed=True, audits=KEYS.copy(), frames=list("012345"),
                                  tree_match=[arm == "mako"]*5, last=STATES[-1],
                                  steps_us=[[key, 1] for key in steps]))
            self.trace += f"OBS fresh {arm}:{seed} workflow\nOBS proof {arm}:{seed} 4\n"

    def verify(self):
        check_guest(0, self.rows, self.trace, lambda seed, digest: STATES[int(digest)])

    def test_complete(self):
        self.verify()

    def test_missing(self):
        self.rows.pop()
        self.assertRaises(ValueError, self.verify)

    def test_mispaired(self):
        self.rows[1]["seed"] = self.rows[2]["seed"]
        self.assertRaises(ValueError, self.verify)

    def test_duplicate_action(self):
        self.rows[0]["steps_us"].insert(6, ["End", 1])
        self.assertRaises(ValueError, self.verify)

    def test_duplicate_read_without_renewal(self):
        self.rows[1]["steps_us"].insert(4, ["read", 1])
        self.assertRaises(ValueError, self.verify)

    def test_missing_audit(self):
        self.rows[-1]["audits"].pop()
        self.assertRaises(ValueError, self.verify)

    def test_wrong_dialog(self):
        self.rows[1]["frames"][3] = "2"
        self.assertRaises(ValueError, self.verify)

    def test_wrong_exit(self):
        self.rows[0]["last"] = ["edited", "changed", "closed"]
        self.assertRaises(ValueError, self.verify)

    def test_unknown(self):
        row = self.rows[1]
        row.update(passed=False, failure="RUN unknown, cause none, verified 0",
                   last=STATES[3], after_failure=STATES[4], audits=KEYS[:3], frames=list("0123"),
                   steps_us=row["steps_us"][:15], stage="y")
        self.verify()
        row["steps_us"].extend([["audit", 1], ["read", 1], ["Escape", 1]])
        row["stage"] = "Escape"
        self.assertRaises(ValueError, self.verify)


if __name__ == "__main__":
    unittest.main()

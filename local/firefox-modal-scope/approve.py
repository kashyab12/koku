"""Private fixture policy. Every action needs its own live identity check."""
import sys
from pathlib import Path

PAGE = ["entry", "section", "form"]
REVIEW = ["entry", "form", "dialog"]
ANCHOR = ["document web", "internal frame", "scroll pane", "panel", "frame"]


class Scope:
    def __init__(self, pid):
        self.pid = pid
        self.frame = frame_for(pid)
        self.page = self.review = None
        self.index = 0

    def check(self, key, generation=None):
        assert key == ("End", "x", "Enter", "opened", "y", "Escape", "returned")[self.index]
        assert self.frame and frame_for(self.pid) == self.frame
        obj, chain, hits = snapshot(self.frame)
        modal = key in ("opened", "y", "Escape")
        assert [r for _, r in chain] == (REVIEW if modal else PAGE) + ANCHOR
        ids = [p for p, _ in chain]
        assert len(set(ids)) == len(ids)
        assert hits == ([ids[2], ids[0]] if modal else [ids[0]])
        paths = [root.rsplit("/", 1)[0] + "/" + item for item in ids]
        assert (self.frame[0], paths[0]) == obj and self.frame[1] == paths[-1]
        if key == "End":
            self.page = paths
        assert self.page[3:] == paths[3:]
        if modal:
            name = query((obj[0], paths[2]), "Get", "org.freedesktop.DBus.Properties",
                         GLib.Variant("(ss)", (acc, "Name")))
            assert name == "Order review" and set(paths[:3]).isdisjoint(self.page)
            if key == "opened":
                self.review = paths
            assert paths == self.review
        elif key == "returned":
            assert set(paths[:3]).isdisjoint(self.page + self.review)
        else:
            assert paths == self.page
        assert frame_for(self.pid) == self.frame
        if generation is not None:
            with (Path.home() / "decision").open("x") as decision:
                decision.write(" ".join([key, str(generation), obj[0],
                                         paths[2] if modal else "-", *paths]))
        print("OBS scope", key, generation, *ids, file=sys.stderr)
        self.index += 1

    def finish(self, key, generation):
        # In the early variant, check the complete live set again after TREE.
        # C then verifies the entire approved path before it can send.
        assert key == ("End", "x", "Enter", None, "y", "Escape", None)[self.index - 1]
        modal = key in ("y", "Escape")
        paths = self.review if modal else self.page
        owner = self.frame[0]
        members = [paths[2], paths[0]] if modal else [paths[0]]
        assert focused(self.frame) == [(owner, p) for p in members]
        with (Path.home() / "decision").open("x") as decision:
            decision.write(" ".join([key, str(generation), owner,
                                     paths[2] if modal else "-", *paths]))
        print("OBS approved", key, generation, file=sys.stderr)

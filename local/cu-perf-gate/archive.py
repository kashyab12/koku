"""Map the two immutable GTK ABBA schedules into separate v1 evidence sets."""
import json
import sys
from hashlib import sha256
from pathlib import Path

from gate import PIN, decode, report, require

ARCHIVES = {
    "results": ("bbc4f63da9436ee5bcc4afcead56aa49c8d2fb52",
                "b51aac2e3aac25ff798e3b0755dd3ce3a9cd226a448430c654ef1e69d84d6055"),
    "gtk-workflows-repeat": ("c7c494e plus GTK CPU changes, archived at f9ba8a7",
                             "778f1c624d4033bf479ee4ca93a2833549dd77bd8d8bddc504b2ed459c87e90f"),
}
EFFECTS = dict(edit=["edited", "saved", "reopened"], calc=["7", "72", "7", "76"],
               dialog=["opened", "closed"], buttons=["7", "6", "42"])


def convert(name, raw):
    revision, digest = ARCHIVES[name]
    require(sha256(raw).hexdigest() == digest, "archive digest mismatch")
    rows = []
    for i, line in enumerate(raw.splitlines()):
        trial = decode(line)
        block, task_index = divmod(i, 4)
        arm = ("cua", "mako", "mako", "cua")[block]
        task = list(EFFECTS)[task_index]
        require((trial["task"], trial["arm"]) == (task, arm), "archive order")
        if trial["passed"]:
            require(trial["effects"] == EFFECTS[task] and "error" not in trial, "missing proof")
        else:
            require(trial["error"], "missing failure")
        rows.append(dict(v=1, task=task, session=("AB", "BA")[block//2], pair=1,
                         arm=arm, order=block % 2 + 1,
                         status="verified" if trial["passed"] else "failed",
                         wall_ms=sum(us for _, us in trial["steps_us"])/1000,
                         cpu_ms=trial["driver_cpu_ms"], final_rss_bytes=1024*trial["rss_kib"]))
    data = "".join(json.dumps(r, separators=(",", ":"))+"\n" for r in rows).encode()
    plan = dict(v=1, tasks=list(EFFECTS), kind="real", scope="component",
                source=f"local/real-apps/{name}.jsonl sha256 {digest}", revision=revision,
                fixture="Mousepad and Galculator on private ARM64 Debian Xvfb",
                method="real-apps/session.sh and flows.py, independent app effects, ABBA",
                cua_version=PIN, pin_verified=True,
                cua_sha256="b1250a39e215b1cce2c0cfe7c6c310e8db33b91ada12e353d49ed12a97348790",
                rows_sha256=sha256(data).hexdigest(), controls="absent",
                load="unknown", equivalent=True, independent=True,
                units=dict(wall_ms="sum of driver calls excluding setup and effect checks",
                           cpu_ms="driver processes through effect checks, 10 ms ticks",
                           final_rss_bytes="driver RSS at final sample, shared pages may overlap"),
                sessions=[dict(id="AB", pairs=1, first="cua"), dict(id="BA", pairs=1, first="mako")])
    report(plan, data)
    return plan, data


if __name__ == "__main__":
    out = Path(sys.argv[1])
    out.mkdir()
    for stem in ARCHIVES:
        source = Path(__file__).resolve().parent.parent / "real-apps" / (stem+".jsonl")
        metadata, mapped = convert(stem, source.read_bytes())
        (out / (stem+".json")).write_text(json.dumps(metadata, indent=2)+"\n", encoding="utf-8")
        (out / (stem+".jsonl")).write_bytes(mapped)

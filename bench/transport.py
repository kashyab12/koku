"""Standalone local pipe calibration at observed payload sizes. Never subtract from RPC."""
import json
import os
import sys
import tempfile

from adapters import Lines, child, require, timed

with tempfile.TemporaryDirectory(dir=os.environ["MAKO_THREAD_SCRATCH_DIR"]) as home:
    with child(["/bin/cat"], home) as echo:
        stream = Lines(echo)
        for size in map(int, sys.argv[1:]):
            require(1 <= size <= 32768, "echo_size")
            payload = b"." * (size - 1)
            for i in range(-1, 100):
                row = dict(task=f"pipe-{size}", driver="cat", i=i)
                with timed(row, "pipe_round_trip"):
                    reply = stream.exchange(payload)
                require(reply == payload, "echo")
                print(json.dumps(dict(row, ok=True)))

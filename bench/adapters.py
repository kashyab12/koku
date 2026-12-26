"""Single-owner adapters. A failed write is terminal, including a lost receipt."""
import base64
import ctypes as c
import io
import json
import os
import select
import subprocess as sp
import tempfile
import time
from contextlib import contextmanager, ExitStack
from time import perf_counter_ns as now


class Stop(Exception):
    """Fixed error names only. Never log tool payloads."""


def require(condition, reason):
    if not condition:
        raise Stop(reason)


@contextmanager
def timed(row, stage):
    start = now()
    try:
        yield
    finally:
        row[stage] = row.get(stage, 0) + (now() - start) / 1e6


@contextmanager
def child(command, home):
    env = dict(PATH="/usr/bin:/bin", HOME=home, TMPDIR=home,
               CUA_DRIVER_RS_TELEMETRY_ENABLED="0", CUA_TELEMETRY_ENABLED="0")
    process = sp.Popen(command, env=env, stdin=sp.PIPE, stdout=sp.PIPE, stderr=sp.DEVNULL)
    try:
        yield process
    finally:
        if process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=3)
            except sp.TimeoutExpired:
                process.kill()
                process.wait()
        try:
            process.stdin.close()
        except BrokenPipeError:
            pass
        process.stdout.close()


class Lines:
    def __init__(self, process):
        self.process = process
        self.buf = bytearray()

    def binary(self, size):
        require(0 < size <= 32 << 20, "image_size")
        end = time.monotonic() + 15
        while len(self.buf) < size:
            remaining = end - time.monotonic()
            require(remaining > 0 and select.select([self.process.stdout], [], [], remaining)[0],
                    "pipe_timeout")
            chunk = os.read(self.process.stdout.fileno(), min(65536, size - len(self.buf)))
            require(chunk, "truncated")
            self.buf.extend(chunk)
        require(len(self.buf) == size, "protocol")
        data, self.buf = self.buf, bytearray()
        return data

    def exchange(self, payload, receive=True):
        if payload is not None:
            self.process.stdin.write(payload + b"\n")
            self.process.stdin.flush()
        if receive:
            end = time.monotonic() + 15
            while b"\n" not in self.buf:
                remaining = end - time.monotonic()
                require(remaining > 0 and select.select([self.process.stdout], [], [], remaining)[0],
                        "pipe_timeout")
                chunk = os.read(self.process.stdout.fileno(), 65536)
                require(chunk and len(self.buf) < 32 << 20, "pipe_closed_or_oversize")
                self.buf.extend(chunk)
            line, _, self.buf = self.buf.partition(b"\n")
            return line


@contextmanager
def embedded(path, version, scratch):
    with tempfile.TemporaryDirectory(dir=scratch, prefix="d") as home, ExitStack() as stack:
        socket = home + "/s"
        require(len(os.fsencode(socket)) < 104, "socket_path")

        def spawn(*args):
            return stack.enter_context(child([path, *args], home))

        check = spawn("--version")
        out, _ = check.communicate(timeout=5)
        require(check.returncode == 0 and out.strip() == f"cua-driver {version}".encode(),
                "version")
        server = spawn("serve", "--embedded", "--no-overlay", "--socket", socket)
        deadline = time.monotonic() + 10
        while not os.path.exists(socket):
            require(server.poll() is None and time.monotonic() < deadline, "startup")
            time.sleep(.01)
        client = Cua(spawn("mcp", "--embedded", "--socket", socket), version)
        client.rpc({}, "initialize", dict(protocolVersion="2025-06-18", capabilities={},
                                         clientInfo=dict(name="fixture", version="1")))
        client.rpc({}, "notifications/initialized", {})
        yield client


class Cua:
    def __init__(self, process, version):
        self.lines = Lines(process)
        self.name = version
        self.seq = 0
        self.modern = version != "0.28.0"

    def rpc(self, row, method, params):
        self.seq += 1
        reply = not method.startswith("notifications/")
        with timed(row, "json_encode"):
            msg = dict(jsonrpc="2.0", method=method, params=params)
            if reply:
                msg["id"] = self.seq
            payload = json.dumps(msg).encode()
        for _ in range(64):
            with timed(row, "rpc_inclusive"):
                line = self.lines.exchange(payload, reply)
            if not reply:
                return
            row["received_bytes"] = row.get("received_bytes", 0) + len(line)
            with timed(row, "json_decode"):
                response = json.loads(line)
            payload = None
            if "id" in response:
                require(response["id"] == self.seq and "result" in response, "rpc")
                result = response["result"]
                data = result.get("structuredContent", {})
                for stage, ms in data.get("timings_ms", {}).items():
                    if stage in ("ax_walk", "preflight", "capture_total", "encode", "total"):
                        if isinstance(ms, (int, float)):
                            key = "server_" + stage
                            row[key] = row.get(key, 0) + ms
                if result.get("isError"):
                    reason = data.get("code")
                    if reason in ("window_not_key", "tool_invocation_failed", "stale_element"):
                        row["tool_code"] = reason
                    raise Stop("tool_error")
                return result
        raise Stop("notifications")

    @contextmanager
    def bind(self, fixture):
        self.target = dict(pid=fixture.pid, window_id=fixture.wid)
        yield self

    def call(self, row, tool, **options):
        return self.rpc(row, "tools/call", dict(name=tool, arguments={**self.target, **options}))

    def observe(self, row, pixels=False):
        args = dict(include_accessibility_tree=not pixels, include_screenshot=pixels)
        if pixels:
            args["max_image_dimension" if self.modern else "max_dimension"] = 800
        if self.modern:
            args["full_output"] = True
        result = self.call(row, "get_window_state", **args)
        data = result.get("structuredContent", {})
        for key, expected in self.target.items():
            require(data.get(key, expected if pixels else None) == expected, "identity")
        if pixels:
            from PIL import Image
            blocks = [b for b in result["content"] if b["type"] == "image"]
            require(len(blocks) == 1, "image_count")
            with timed(row, "image_decode"):
                raw = base64.b64decode(blocks[0]["data"], validate=True)
                row["image_bytes"] = len(raw)
                image = Image.open(io.BytesIO(raw))
                row["format"] = image.format
                row["image_identity"] = all(k in data for k in self.target)
                return image.convert("RGB")
        return [(x.get("label"), x.get("value"), x.get("element_token"))
                for x in data["elements"]]

    def set(self, row, name, token, value):
        require(token is not None, "token")
        self.call(row, "set_value", element_token=token, value=value)


class Native:
    name = "md"

    def __init__(self, path):
        self.lib = c.CDLL(str(path))
        ptr, string, i, u, gen = c.c_void_p, c.c_char_p, c.c_int32, c.c_uint32, c.c_uint64
        output = c.POINTER(u)
        for name, args in {
            "open": [i, string, u, c.POINTER(ptr)], "close": [ptr],
            "wait": [ptr, gen, u, c.POINTER(gen)],
            "tree": [ptr, ptr, u, output], "frame": [ptr, ptr, u, output, output],
            "send": [ptr, gen, i, string, string, string, i, i, i, i],
        }.items():
            fn = getattr(self.lib, "md_" + name)
            fn.argtypes = args
            fn.restype = None if name == "close" else i
        self.buffer = c.create_string_buffer(16 << 20)

    @staticmethod
    def check(result):
        if result != 1:
            raise Stop(f"md_{result}")

    @contextmanager
    def bind(self, fixture):
        self.handle = c.c_void_p()
        self.check(self.lib.md_open(fixture.pid, fixture.title.encode(), 0, c.byref(self.handle)))
        require(self.handle.value, "null_session")
        try:
            yield self
        finally:
            self.lib.md_close(self.handle)

    def observe(self, row, pixels=False):
        generation = c.c_uint64()
        used = c.c_uint32()
        size = len(self.buffer)
        with timed(row, "generation"):
            self.check(self.lib.md_wait(self.handle, 0, 0, c.byref(generation)))
            require(generation.value > 0, "generation")
        if pixels:
            from PIL import Image
            height = c.c_uint32()
            with timed(row, "capture"):
                self.check(self.lib.md_frame(self.handle, self.buffer, size,
                                             c.byref(used), c.byref(height)))
            dims = used.value, height.value
            count = 4 * used.value * height.value
            require(0 < count <= size, "dimensions")
            row.update(image_bytes=count, format="BGRA")
            with timed(row, "image_decode"):
                return Image.frombytes("RGB", dims, self.buffer[:count], "raw", "BGRX")
        with timed(row, "tree"):
            self.check(self.lib.md_tree(self.handle, self.buffer, size, c.byref(used)))
        require(0 < used.value <= size, "tree_size")
        row["received_bytes"] = used.value
        with timed(row, "json_decode"):
            nodes = json.loads(self.buffer[:used.value])
        return [(x["name"], x.get("value"), generation.value if x["role"] == "textbox" else None)
                for x in nodes]

    def set(self, row, name, token, value):
        require(token, "not_textbox")
        with timed(row, "send"):
            self.check(self.lib.md_send(self.handle, token, 2, b"textbox", name.encode(),
                                        value.encode(), 0, 0, 0, 0))


class Render:
    """Separate control. No window-server capture and no desktop driver."""
    name = "render"

    @contextmanager
    def bind(self, fixture):
        self.pipe = fixture.pipe
        yield self

    def observe(self, row, pixels):
        from PIL import Image
        require(pixels, "expected_pixels")
        with timed(row, "render_rpc"):
            header = json.loads(self.pipe.exchange(b"render"))
            row["format"] = "PNG"
            for stage in ("render", "png"):
                row[stage] = row.get(stage, 0) + header[stage]
            row["image_bytes"] = row.get("image_bytes", 0) + header["bytes"]
            with timed(row, "receive_tail"):
                png = self.pipe.binary(header["bytes"])
        with timed(row, "image_decode"):
            return Image.open(io.BytesIO(png)).convert("RGB")


class WorkerReads:
    """Include worker IPC and generation checks for read-only AX tasks."""
    name = "worker"

    def __init__(self, binary, adapter):
        self.binary = binary
        self.adapter = adapter

    @contextmanager
    def bind(self, fixture):
        from engine.client import Worker
        with Worker(self.binary, self.adapter) as worker:
            Native.check(worker.bind(fixture.pid, fixture.title).status)
            self.worker = worker
            yield self

    def observe(self, row, pixels=False):
        from engine.client import TREE, words
        require(not pixels, "worker_ax_only")
        with timed(row, "tree"):
            reply = self.worker.call(TREE, words(4 * 1024 * 1024))
            Native.check(reply.status)
        require(reply.generation > 0 and reply.data, "worker_observation")
        row["received_bytes"] = len(reply.data) + 36
        with timed(row, "json_decode"):
            nodes = json.loads(reply.data)
        return [(x["name"], x.get("value"), None) for x in nodes]

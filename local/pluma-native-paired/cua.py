"""Only the CUA arm. The parent owns Pluma and both audits."""
import os, re, subprocess, sys, time
from pathlib import Path
import smoke

home = Path.home()
driver = "/work/cua-driver"
socket = str(home / "driver.sock")
if os.getuid() == 0 or os.listdir("/sys/class/net") != ["lo"] or not Path("/.dockerenv").exists():
    raise RuntimeError("guest only")
daemon = subprocess.Popen([driver, "serve", "--embedded", "--socket", socket], stdout=sys.stderr)
try:
    for _ in range(200):
        if Path(socket).is_socket():
            break
        time.sleep(.05)
    if not Path(socket).is_socket():
        raise RuntimeError("daemon")
    rpc = smoke.Mcp(driver, socket, os.environ, sys.stderr)
    try:
        init = rpc.request("initialize", {"protocolVersion":"2025-06-18", "capabilities":{},
                                          "clientInfo":{"name":"conformance","version":"1"}})
        if "result" not in init:
            raise RuntimeError("initialize")
        rpc.proc.stdin.write('{"jsonrpc":"2.0","method":"notifications/initialized"}\n')
        rpc.proc.stdin.flush()
        s = smoke.Smoke(rpc, home)
        sys.stdout.write("Y")
        sys.stdout.flush()
        for line in sys.stdin:
            op, arg = line.rstrip("\n").split(" ", 1)
            if op == "bind":
                pid, title = arg.split(" ", 1)
                s.pid = int(pid)
                listed = s.call("list_windows", {"pid":s.pid})
                if listed.is_error:
                    raise RuntimeError("list_windows")
                s.window_id, = [w["window_id"] for w in listed.structured.get("windows", [])
                                if w["pid"] == s.pid and w["title"] == title]
            elif op == "read":
                state = s.read(full_output=True)
                if state.is_error:
                    raise RuntimeError("get_window_state")
                matches = [m.group() for _, text in smoke.rows(smoke.tree(state))
                           if " @(" in text and re.fullmatch(smoke.ENTRY, re.split(r'["\[]', text, 1)[0].strip(), re.I)
                           for m in re.finditer(r"[a-z]*order [0-9]{2}", text)]
                if matches != [arg]:
                    raise RuntimeError(("editor", matches))
            elif op == "key":
                *mods, key = arg.split("+")
                r = s.call("press_key", dict(pid=s.pid, window_id=s.window_id,
                           delivery_mode="foreground", modifiers=mods, key=key))
                if r.is_error:
                    raise RuntimeError((r.first_line(), r.structured.get("refusal")))
            elif op == "stale":
                r = s.call("set_value", {"element_token":"s0fffffff:0","value":"q"})
                if not r.is_error or (r.structured.get("refusal") or {}).get("code") != "stale_element_token":
                    raise RuntimeError("expected stale_element_token")
            elif op == "exit":
                break
            else:
                raise RuntimeError("command")
            sys.stdout.write("Y")
            sys.stdout.flush()
    finally:
        rpc.close()
finally:
    daemon.terminate()
    daemon.wait()
sys.stdout.write("Y")
sys.stdout.flush()

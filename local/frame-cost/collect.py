"""Write CSV to stdout. With --batch, emit a Windows batch file instead."""
import subprocess
import sys

header = "width,height,density,run,pair,phase,path,wall_us,cpu_us,gpu_us,transfer_submit_us,sync_us,peak_bytes,buffer_bytes,cycles,changed,status"


def cases(adapter):
    for run in (1, 2):
        paths = ["cpu", "resident", "upload"]
        for path in paths if run == 1 else reversed(paths):
            yield 1920, 1080, 10, run, adapter, path, 1
        sizes = [(127, 97), (640, 360), (1280, 720), (1920, 1080), (3840, 2160)]
        for w, h in sizes if run == 1 else reversed(sizes):
            for density in (0, 10, 100):
                yield w, h, density, run, adapter, "warm", 24


if __name__ == "__main__":
    exe = sys.argv[1]
    adapter = int(sys.argv[2])
    if not 0 <= adapter <= 31:
        raise ValueError("adapter must be in 0..31")
    if exe == "--batch":
        print("@echo off")
        print("echo " + header)
        for args in cases(adapter):
            print(r".\d3d.exe", *args, "|| exit /b 1")
    else:
        print(header, flush=True)
        for args in cases(adapter):
            subprocess.run([exe, *map(str, args)], check=True, timeout=20)

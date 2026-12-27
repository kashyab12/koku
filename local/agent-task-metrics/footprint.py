"""Run only in the isolated build container after both pins are checked."""
import os
import subprocess

for files in (["cua-driver"], ["platform/linux/libmd_linux.so", "out/worker"]):
    paths = set()
    for filename in files:
        for word in subprocess.check_output(["ldd", filename]).decode().split():
            if word.startswith("/"):
                paths.add(os.path.realpath(word))
    print(files, len(paths), sum(os.stat(path).st_size for path in paths))

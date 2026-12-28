# Listening Writer lifecycle and same-path reopen

Public mako-driver 5d41dcd28608a467e2781e0456dbbf2726cb8af0, 2026-12-27.
This is a cooperative fixture only. Keep native long input refused and exact
opcode 8 disabled. No worker, global input, default change or performance claim.

## Why close alone failed

A separate generated read-only experiment used a writable model without
editing or storing it. The sole unmodified document closed and its file lock
disappeared. The original process still owned its listening socket with zero
components and zero frames. Terminating that empty private UNO desktop returned
true. The launcher exited normally with code zero. The Writer and launcher
PIDs, listening inode, socket path and profile lock disappeared. The full disk
stamp and digest matched the initial file. See probe.json.

lifecycle.py requires the retained binding, clean sole model, frame, focus,
path, profile and command-line accept argument, socket inode ownership and
launcher process group. It checks ownership again after close and refuses to
terminate a nonempty desktop. The original 15 seconds covers the entire check
through disappearance. A veto, timeout, exception or remaining lock fails.
No lock deletion or forced process exit counts as evidence.

experiment.patch applies only to a staged experiment.py. The original grants
and four negative controls remain intact. The base audit.py already includes
the marker fix. saved.py further requires exactly one empty unadorned break
after character 3788 in the only paragraph, with both text segments exact.
The whole file is hashed and its metadata checked across reads. This checks
the generated XML body and byte stability after store. It does not independently
predict Writer's serialized metadata or cover arbitrary documents.

## Reproduction

Use only a private disposable staging directory with the referenced local
sources, Python 3.10+, patch, a cached pinned ARM64 Debian image and Docker.
Fetch verified packages on the host before guest creation. Use a fresh
directory for every attempt. Never rerun an uncertain operation. The guest
has no mounts or external network. Each case gets a new home, Xvfb and bus.
The random pipes offer privileged local access. Never use a real session.

~~~sh
set -eu
h=local/writer-clean-reopen
work=$(mktemp -d)
echo "$work"
export TMPDIR="$work"
python3 -B local/writer-logical-boundaries/prepare.py "$work"
sed '/docker cp .*cua/,$d' local/writer-reliability/setup.sh >"$work/setup.sh"
trap 'if test -s "$work/id"; then docker rm -f "$(cat "$work/id")" >/dev/null; fi' EXIT
sh "$work/setup.sh" "$work" "$work/id" >"$work/install.log" 2>&1
sh "$h/probe-host.sh" "$work" >"$work/probe.log" 2>&1
sh "$h/run.sh" "$work"
~~~

The trap discards the container after evidence collection. The negative
controls end at refusal and make no lifecycle claim. The stale control
intentionally edits a separate disposable model and refuses its store.
The prior incomplete schedule and forensic failure remain in
writer-cooperative-save. setup-failure.txt records a separate aborted
installation during archive transfer before any Writer process launched.
The completed verified package set went to a new container.

The fixture cannot exclude a race between independent observations, transient
changes, reused proxies or replacement after approval. No conditional store,
durable identity or general native automation guarantee follows.

## Recorded result

Writer GTK3 4:7.4.7-1+deb12u14 on Debian ARM64. The pre-run declaration
SHA256 was aadd5d3c88fdc425ae631bb05ad2bac26f33c07ba82ae828f97e4a512c5b056b.
The commands above combine setup and cleanup. The recorded run separated
these steps to inspect evidence before disposal.

All four controls passed. Split and suffix failed logical comparison, wrong
recipient failed before dispatch, and identical bytes on a different inode
invalidated the stale save grant. Primary inserted one x and stored once.
The clean reopened model had one 5848-character paragraph, direct AT-SPI
fragments 3788 and 2060 and a focused collapsed caret at zero. primary.png
shows the reopened guest before its final close. The original path, saved
stamp and guard remained stable. Both target processes and the guard passed
the same lifecycle checks as the probe. No soffice.bin remained at teardown.

Verify the retained evidence offline from the driver root with

~~~sh
h=local/writer-clean-reopen
(cd "$h" && shasum -a 256 -c declaration.sha256)
python3 -B local/writer-cooperative-save/test.py
python3 -B "$h/test.py" "$h/results.jsonl"
~~~

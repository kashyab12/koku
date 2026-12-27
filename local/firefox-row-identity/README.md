# Read-only Firefox row observer

Use driver 288b6560fc3a19f91dd81b1b5fad8d628b24c325. Run tests and recheck the recorded results from this directory with Python 3, assertions enabled.

    shasum -a 256 -c frozen.sha256
    python3 -B test.py
    python3 -B audit.py

For a new offline guest, from the pinned root with a fresh private TMPDIR and Docker on ARM64, run the following once. Only the disposable Debian builder installs packages before disconnect. No browser starts there. No directory sharing. The guest has no NIC and uses only its own in-memory root. Never point these scripts at an existing desktop or profile.

    set -eu
    l=local/firefox-row-identity
    t=$(mktemp -d "$TMPDIR/observer.XXXXXXXX")
    sh -e "$l/provision.sh" >"$t/id"
    trap 'docker rm -f "$(cat "$t/id")" >/dev/null' EXIT
    python3 -B "$l/run.py" "$t/out" <"$t/id"
    cp "$t/out/rows" "$t/rows.jsonl"
    cp "$l/audit.py" "$l/classify.py" "$t/"
    (cd "$t" && python3 -B audit.py)

Keep only the audited JSONL. Remove the private temporary directory. A failed run stops the schedule. Inspect its private console before discarding it. Debian package versions may drift.

The launcher extracts just the Firefox profile function, local orders HTML and list, PID lookup and Gio setup from desktop-matrix, chromium-matrix and firefox-modal-scope. No worker, authorization, input, saved screenshots, real profiles, names or accessible text. The modal observer's two-bit query is excluded. The replacement follows firefox-continuity/experiment.diff and platform/linux/driver.c. It requests canonical recursive GetMatches on the frame, MATCH_ANY states 6, 12, 16 and 27, empty attributes ALL, zero role vector ANY, empty interfaces ALL, no inversion and limit three.

The only clock is guest monotonic microseconds relative to each process start. Each sequence has the request begin and reply end, ordered hits and a change classification relative to the previous reply. All IDs are local aliases for bus owner and path pairs. Within a launch they may be reused by Firefox. A reply at three can hide more rows. No absence from a capped set proves removal.

On change, at the cap, during load and at checkpoints each row includes both state words, the decoded filter flags and the first state response time at. New rows come first, in reverse reply order within each priority group. Each path is a list of ID, standard role and reverse multiplicity in the reported parent's children. The final frame has no parent test. Missing data stays null. Each row ends with another state read and time done. Calls are sequential and non-atomic. A later true bit is a possible explanation only. A missing read or no true bit cannot identify the match. Fixture scope requires the original document path and reciprocal edges to the original frame. Chrome denotes a frame path without a document role. No independent lifetime guarantee.

The marker requests open and close after a focused fixture baseline and after an open checkpoint respectively. Phase labels describe observation windows, not the instant JavaScript ran. Each marker window has up to 250 queries or 3.5 guest seconds plus a later checkpoint. Each case has a 150 second guest process budget. The controls use a separate fresh profile each.

An in-memory color check waits for the synthetic orders panel to paint before binding on the three fixture cases. No image is written. Gio deadlines are 15 seconds for slow emulated startup. A preliminary guest failed to read the observer before Firefox launch because tar included the private staging directory itself. The launcher now archives files explicitly. A second guest (7623) observed three empty load sets then timed out during GetMatches before paint readiness was required. No marker, subsequent fixture or other action followed that failure. The revised schedule starts in a fresh guest with different seeds.

## Timer supplement

Run the same commands substituting "$l/timed/run.py" for "$l/run.py" and using a new scratch directory. To check archived observations, from this directory run

    (cd timed && shasum -a 256 -c frozen.sha256 && python3 -B ../audit.py)

This separate schedule dispenses with image requests in the page. It opens the dialog after 10 seconds and requests close 9.5 seconds later. The observer samples for up to 600 replies or 24 seconds from baseline, then checks the frame again. Timer uses showModal directly. Submit changes the synthetic list and calls requestSubmit, which runs the local onsubmit handler. Delayed adds a nested ARIA modal after three seconds open and removes it after another 3.5 seconds. These are fixture timers, with no worker, user input or observer commands to the browser. The time windows do not guarantee events were observed.

The frozen manifests cover guest code and launchers. The first offline audit mistakenly used the final document ID during load, before the observer had pinned that path. The audit now recomputes scope with no anchor during load. The doc field in each record is the final pinned ID. Load's "other document" means unanchored in this phase. The audit also recognizes the separate timed schedule. No raw data edits.

Run `python3 -B check_gains.py` here to verify the two archived gains.

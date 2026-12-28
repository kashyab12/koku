# Synthetic integration check

Run from the checkout. The SDK package excludes the fake worker and tests. The test launcher
needs macOS or Linux, Clang, pkg-config, simdjson 4.6.4 and Node 24. Only
the test launcher uses POSIX. Run in a trusted empty build directory with
standard descriptors open, no inherited private handles and normal child
reaping. Never substitute a desktop adapter. The fake target is compiled
in and the launcher supplies a private worker environment.

Set out to an absolute path for a new private build.

~~~sh
mkdir -p "$out"
cp local/tests/harness/client.mjs "$out/"
npm install --prefix "$out" --ignore-scripts --no-audit --no-fund @modelcontextprotocol/sdk@1.32.3
for mode in release sanitize; do
    dir="$out/$mode"
    sh local/tests/harness/build.sh "$dir" "$mode"
    "$dir/unit"
    node local/tests/harness/test.mjs "$dir"
    node "$out/client.mjs" "$dir/koku"
done
~~~

The SDK test opens one persistent transport. The framing tests temporarily
rename the generated fake library. Do not run them concurrently in one build
directory. The worker must exit on EOF after an acknowledged close.

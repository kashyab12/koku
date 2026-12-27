from pathlib import Path
state=Path('state.cpp').read_text()
race=Path('race.cpp').read_text()
injection=race[race.index('    auto mode = getenv("RACE");'):]
injection=injection[:injection.index('    q.revalidate(e);')]
focus=race[race.index('        // Inject a different GUI-thread'):]
focus=focus[:focus.index('        if (active !=')]
point='    q.revalidate(e);\n#ifdef MD_UIA_ACTION\n    before'
assert point in state
Path('race-state.cpp').write_text(state.replace(point,injection+point)
    .replace('        if (active !=',focus+'        if (active !=')
    .replace('    auto &s = *watching;', '''    auto &s = *watching;
    // Deterministically drop every object event, including duplicate insertion.
    if (event >= EVENT_OBJECT_CREATE)
        return;'''))
def trace(marker, label):
    global state
    assert state.count(marker)==1
    state=state.replace(marker,marker+'\n        fprintf(stderr, "'+label+'\\n");')
trace('Element resolve() const {','resolve')
trace('if (!q.request) {','compile')
trace('if (e) {\n        int owner = 0;', 'hit')
Path('trace-state.cpp').write_text(state)
bench=Path('bench.cpp').read_text()
Path('test.cpp').write_text(bench.replace('} else if (!strcmp(cmd, "invalidate")) {',r'''} else if (!strcmp(cmd, "refresh")) {
            printf("%d\n", md_wait(s, 0, 0, &gen));
        } else if (!strcmp(cmd, "invalidate")) {'''))
p=Path('checks/run.mjs')
s=p.read_text().split('const baseline =')[0]
p.write_text(s+'''const baseline = ["seed", 0, 0];
assert.equal(await target("refresh"), 1);
assert.equal(await target("present"), 1);
assert.equal(await target("press"), 1);
assert.deepEqual(await target("audit"), ["seed", 1, 0]);
assert.equal(await target("refresh"), 1);
assert.equal(await target("present"), 1);
assert.equal(await target("invalidate"), true);
assert.equal(await target("press"), -3);
assert.equal(await target("refresh"), 1);
assert.equal(await target("press"), 1);
assert.deepEqual(await target("audit"), ["seed", 2, 0]);
assert.deepEqual(await decoy("audit"), baseline);
assert.deepEqual(readFileSync("checks.log", "utf8").trim().split(/\\s+/), [
  "compile", "resolve", "hit", "resolve",
  "resolve", "resolve", "resolve",
]);
writeFileSync("passed.log", "one plan, probe hit, stale refusal, cold search, unchanged decoy\\n", {flag:"wx"});
process.exit(0);
''')

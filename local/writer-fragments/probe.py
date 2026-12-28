"""Run only via session.sh in the throwaway fixture."""
import json
import sys
from contextlib import ExitStack
from pathlib import Path

import observer as t
from audit import classify, digest, require

A, S, o = t.Atspi, t.S, t.o
screen = A.CoordType.SCREEN


def fixture(case, nonce):
    original, guard, source, protected = t.documents("long", nonce, o.document)
    if case == "suffix":
        source = source.replace(nonce.encode(), ("z" + nonce[1:]).encode())
    elif case == "split":
        source = source.replace(b" Section 53", b"<text:s/></text:p><text:p>Section 53")
    elif case in ("small", "large"):
        size = 10 if case == "small" else 14
        source = source.replace(b"<office:body>", f"""<office:styles
 xmlns:style="urn:oasis:names:tc:opendocument:xmlns:style:1.0"
 xmlns:fo="urn:oasis:names:tc:opendocument:xmlns:xsl-fo-compatible:1.0">
 <style:default-style style:family="paragraph">
 <style:text-properties fo:font-size="{size}pt"/></style:default-style>
 </office:styles><office:body>""".encode())
    else:
        require(case == "primary", "case")
    return original, guard, source, protected


def rect(b):
    return [b.x, b.y, b.width, b.height]


def snapshot(win, driver):
    def generation():
        g = driver.worker.wait()
        require(g.status == 1, "no generation")
        return g.generation

    before = generation()
    node = o.editor(win, "writer")
    doc = node.get_parent()
    require(doc.get_role_name() == "document text" and o.children(doc) == [node], "document")
    nodes = []
    held = []
    while node is not None:
        require(len(nodes) < 8 and node not in held, "cycle or overflow")
        held.append(node)
        require(node.get_parent() == doc and node.get_process_id() == win.get_process_id()
                and node.get_role_name() == "paragraph" and o.state(node, S.EDITABLE)
                and not o.state(node, S.DEFUNCT), "foreign or stale")
        count = node.get_character_count()
        require(0 < count <= 8192, "character budget")
        value = node.get_text(0, -1)
        require(value == node.get_text(0, count) and len(value) == count, "range")
        edges = {"from": [], "to": []}
        next_node = None
        for r in node.get_relation_set():
            key = r.get_relation_type().value_nick
            require(key in ("flows-from", "flows-to") and r.get_n_targets() == 1, "relation")
            target = r.get_target(0)
            require(target and not edges[key[6:]], "ambiguous relation")
            edges[key[6:]].append(target.path)
            if key == "flows-to":
                next_node = target
            else:
                require(len(held) >= 2 and target == held[-2], "wrong predecessor")
        nodes.append(dict(id=node.path, index=node.get_index_in_parent(),
                          focus=o.state(node, S.FOCUSED), showing=o.state(node, S.SHOWING),
                          caret=node.get_caret_offset(), box=rect(node.get_extents(screen)),
                          attrs=node.get_attributes(), accessible_id=node.get_accessible_id(),
                          endpoints=[rect(node.get_character_extents(i, screen)) for i in (0, count-1)],
                          runs=[list(node.get_attribute_run(i, False)) for i in (0, count-1)],
                          size=node.get_attribute_run(0, True)[0]["size"],
                          count=count, value=value, at_end=node.get_text(count, -1),
                          past_end=node.get_text(count, count+100), **edges))
        node = next_node
    return dict(doc=doc.path, pages=doc.get_attributes(), viewport=rect(doc.get_extents(screen)),
                nodes=nodes, before=before, after=generation())


def run(case, nonce):
    home = Path.home()
    original, guard, source, protected = fixture(case, nonce)
    target, sibling = home/"order-10.fodt", home/"order-01.fodt"
    target.write_bytes(source)
    sibling.write_bytes(protected)
    A.get_desktop(0)
    with ExitStack() as stack:
        log = stack.enter_context((home/"log").open("w"))
        driver = o.connect(stack, log, {"arm": "mako"})
        _, other = o.launch(stack, log, sibling, "decoy", "writer")
        _, win = o.launch(stack, log, target, "target", "writer")
        title = win.get_name()
        xid = o.active(win, title)
        summary = t.status(win, original)[1].get_text(0, -1)
        driver.bind(win.get_process_id(), title)
        for attempt in range(5):
            reply = driver.worker.call(t.client.TREE, t.client.words(1048576), budget=5000)
            if reply.status != -3:
                break
        require(reply.status == 1, "TREE")
        value = t.unique((n["value"] for n in json.loads(reply.data)
                          if n["role"] == "paragraph" and "value" in n), "driver paragraph")
        first = snapshot(win, driver)
        second = snapshot(win, driver)
        try:
            verdict = classify(first, second, original.encode())
        except ValueError as exc:
            if case != "suffix" or str(exc) != "byte mismatch":
                raise
            verdict = str(exc)
        require(case != "suffix" or verdict == "byte mismatch", "missed changed suffix")
        require(reply.generation == first["before"], "stale TREE")
        require(o.contents(o.editor(other, "writer"), "writer") == guard and
                target.read_bytes() == source and sibling.read_bytes() == protected, "document drift")
        require(o.active(win, title) == xid, "foreground")
        if case == "primary":
            o.proof(case)
        for n in first["nodes"]:
            n["sha256"] = digest(n.pop("value"))
        print(json.dumps(dict(case=case, nonce=nonce, status=summary, verdict=verdict,
                              driver=dict(stale=attempt, generation=reply.generation, count=len(value),
                                          sha256=digest(value), exact=value == original),
                              independent=first)), flush=True)


run(*sys.argv[1:])

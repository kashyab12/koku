"""Join offline only. No event here affects or retries an action."""
import base64
import json
from pathlib import Path
import re
import sys
from stage_witness import plans


def events(text, seed):
    rows = []
    for token in re.findall(r'^OBS FW1_(.*)$', text, re.M):
        event = json.loads(base64.b64decode(token, validate=True))
        if (event['seed'] != seed or event['seq'] != len(rows)+1 or
                (event['event'] == 'start') != (not rows)):
            raise ValueError('unexpected document, seed or sequence')
        rows.append(event)
    return rows


def control(text):
    rows = events(text, '6102')
    hits = [e for e in rows if e['event'] == 'focusin']
    for e in hits:
        print(e['seq'], e['active'], e['modal'], e['current'], e['connected'])
    if not rows:
        raise ValueError('no controls')


def old_gone(block):
    entered = re.findall(r'^OBS enter (.*)$', block, re.M)
    if len(entered) != 1:
        return False
    owner, page, doc, frame = entered[0].split()
    return re.findall(r'^OBS after (.*)$', block, re.M) == [
        f'{owner} {page} org.freedesktop.DBus.Error.UnknownObject',
        f'{owner} {doc} document web', f'{owner} {frame} frame']


def removed(block):
    paths = dict((key, ids.split()) for key, ids in re.findall(
        r'^OBS scope (End|Enter|opened|returned) False (.*)$', block, re.M))
    entered = re.findall(r'^OBS enter (.*)$', block, re.M)
    if len(entered) != 1 or set(paths) != {'End', 'Enter', 'opened', 'returned'}:
        return False
    old, modal, new = (paths[k] for k in ('Enter', 'opened', 'returned'))
    owner, page, doc, frame = entered[0].split()
    if (not all(len(p) == 8 for p in paths.values()) or old != paths['End']
            or old[3:] != new[3:] or old[3:] != modal[3:]
            or len(set(old[:3]+modal[:3]+new[:3])) != 9
            or [p.split('/')[-1] for p in [page, doc, frame]] != [old[0], old[3], old[-1]]):
        return False
    return old_gone(block)


def stable(e, seed):
    return (e['document'] and e['decoy'] and e['guard'] == 'B'+seed and
            e['review'] and e['same'] and e['connected'] and e['current'] == 'page')


def controls(root):
    rows = events((root/'controls.txt').read_text(), '6102')
    if json.loads((root/'controls.jsonl').read_text()) != {'control': 'finished'}:
        raise ValueError('control did not finish')
    start = rows[0]
    hits = [e for e in rows if e['event'] == 'focusin']
    guard, original, review, inner, back, returned, clone = hits[-7:]
    if not (start['active'] == 'page' and all(stable(e, '6102') for e in
            rows[:returned['seq']]) and guard['active'] == 'guard'
            and original['active'] == returned['active'] == 'page'
            and not returned['modal'] and not returned['open']
            and review['active'] == back['active'] == 'memo'
            and review['modal'] == back['modal'] == ['review']
            and len(inner['modal']) == 2 and inner['modal'][0] == 'review'
            and inner['modal'][1].startswith('other') and inner['active'].startswith('other')
            and clone['current'] == clone['active'] and clone['active'].startswith('other')
            and clone['document'] and not clone['same'] and not clone['connected']):
        raise ValueError('control identity mismatch')
    print('Controls: guard, nested modal, two returns, disconnected original and focused clone.')


def continuity(rows, seed):
    if not rows or not all(stable(e, seed) and e['event'] != 'pagehide'
                           and e['modal'] == (['review'] if e['open'] else [])
                           and e['active'] != 'guard' for e in rows):
        return False
    downs = [e for e in rows if e['event'] == 'keydown']
    if [e['key'] for e in downs] != ['End', 'x', 'Enter', 'y', 'Escape']:
        return False
    for e, target, value, note in zip(downs, ['page']*3 + ['memo']*2,
            ['Z'+seed, 'A'+seed] + ['xA'+seed]*3, ['memo']*4 + ['ymemo']):
        if not (e['trusted'] and e['focused'] and e['active'] == target == e['source']
                and e['open'] == (target == 'memo') and e['value'] == value and e['memo'] == note):
            return False
    def seen(kind, source, active, opened, first, last):
        return any(e['event'] == kind and e['trusted'] and e['source'] == source
                   and e['active'] == active and e['focused'] and e['open'] == opened
                   for e in rows[first:last])
    _, x, enter, y, escape = [e['seq'] for e in downs]
    return (seen('input', 'page', 'page', False, x, enter)
            and seen('focusin', 'memo', 'memo', True, enter, y)
            and seen('input', 'memo', 'memo', True, y, escape)
            and seen('cancel', 'review', 'memo', True, escape, None)
            and seen('focusin', 'page', 'page', False, escape, None)
            and seen('close', 'review', 'page', False, escape, None)
            and rows[-1]['value'] == 'xA'+seed and rows[-1]['memo'] == 'ymemo'
            and not rows[-1]['open'] and rows[-1]['active'] == 'page')


def join(row, block):
    rows = events(block, row['seed'])
    same = continuity(rows, row['seed'])
    gone = row['arm'] == 'mako' and removed(block)
    return dict(arm=row['arm'], seed=row['seed'], passed=row['passed'],
                failure=row.get('failure'), audits=row['audits'], count=len(rows),
                down=[e['key'] for e in rows if e['event'] == 'keydown'],
                last=({k: rows[-1][k] for k in ['value','guard','memo','open','active']} if rows else None),
                original_all_samples=bool(rows) and all(stable(e, row['seed']) for e in rows),
                old_unknown_object=old_gone(block),
                same_return=same, removed_and_rebound=gone, joint=same and gone)


def main(root):
    import check
    check.schedule = lambda i: [tuple(pair.split(':')) for pair in plans[i].split()]
    controls(root)
    rows = check.load(root/'results')
    check.summary(rows)
    blocks = [b for i in range(2) for b in
              (root/'results'/f'{i}.txt').read_text().split('OBS fresh ')[1:]]
    joined = [join(row, block) for row, block in zip(rows, blocks, strict=True)]
    for item in joined:
        print(json.dumps(item))
    print('DOM returns', sum(j['same_return'] for j in joined),
          'joint', sum(j['joint'] for j in joined))


if __name__ == '__main__':
    main(Path(__file__).resolve().parent)

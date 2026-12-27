"""One record per disposable profile. Never create a missing record on resume."""
import json, os, socket, sqlite3, sys
from pathlib import Path

home = Path.home()
record = home/'request.db'


def create():
    record.touch(exist_ok=False)
    with sqlite3.connect(record) as db:
        db.execute('pragma synchronous=FULL')
        db.execute('create table request(id text primary key, state text not null)')
        db.execute("insert into request values('save-A-v2','approved')")


def read():
    with sqlite3.connect(record.as_uri()+'?mode=ro', uri=True) as db:
        [(state,)] = db.execute("select state from request where id='save-A-v2'")
        return state


def advance(before, after):
    with sqlite3.connect(record.as_uri()+'?mode=rw', uri=True) as db:
        db.execute('pragma synchronous=FULL')
        updated = db.execute("update request set state=? where id='save-A-v2' and state=?",
                             (after,before)).rowcount
    return updated == 1


def report(event):
    print(json.dumps([event,read()]),flush=True)


def consume(cancel):
    report('ready')
    if input() != 'go':
        raise RuntimeError('barrier')
    if not advance('approved','cancelled' if cancel else 'unknown'):
        return report('spent')
    if cancel:
        return report('cancelled')
    report('claimed')
    if input() != 'send':
        raise RuntimeError('gate')
    with socket.socket(socket.AF_UNIX) as conn:
        conn.connect(str(home/'relay'))
        conn.sendall(b'save-A-v2\n')
        with conn.makefile('rb') as stream:
            if stream.read(128) != b'ack-save-A-v2\n':
                raise RuntimeError('missing or invalid receipt')
    if not advance('unknown','acknowledged'):
        raise RuntimeError('lost claim')
    report('received')


if __name__ == '__main__':
    mode, = sys.argv[1:]
    if mode == 'restart':
        report('recovered')
    elif mode in ('cancel','save'):
        consume(mode == 'cancel')
    else:
        raise ValueError(mode)

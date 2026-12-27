import json, socket, sqlite3, sys
from pathlib import Path

db = Path.home()/'ledger'


def create():
    db.touch(exist_ok=False)
    with sqlite3.connect(db) as con:
        con.execute('create table grants(id text primary key, frame text unique, state text)')


def register(grant):
    with sqlite3.connect(db.as_uri()+'?mode=rw',uri=True) as con:
        con.execute("insert into grants values(?,?,'approved')",(grant['id'],json.dumps(grant)))


def transition(key, old, new):
    with sqlite3.connect(db.as_uri()+'?mode=rw',uri=True) as con:
        con.execute('pragma synchronous=FULL')
        [(payload,)] = con.execute('update grants set state=? where id=? and state=? returning frame',
                                   (new,key,old))
    return payload


def ledger():
    with sqlite3.connect(db.as_uri()+'?mode=ro',uri=True) as con:
        return dict(con.execute('select id,state from grants'))


if __name__ == '__main__':
    key, step = sys.argv[1:]
    frame = transition(key,'approved','unknown')
    with socket.socket(socket.AF_UNIX) as sock:
        sock.connect(str(Path.home()/('step'+step)))
        sock.sendall(frame.encode())
        with sock.makefile('rb') as stream:
            reply = stream.read(128)
    for outcome in ['acknowledged','refused']:
        if reply == (outcome+' '+key+'\n').encode():
            transition(key,'unknown',outcome)
            break
    else:
        raise RuntimeError('no receipt')

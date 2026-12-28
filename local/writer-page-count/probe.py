"""Disposable guest only. Never open an existing document."""
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import secrets
import subprocess as sp
import sys
import threading
import time
from xml.etree import ElementTree as ET

from run import o, direct, Atspi
from compare import check, compare
from contract import content
from observe import listener
import uno
import unohelper
from com.sun.star.document import XDocumentEventListener

mode, = sys.argv[1:]
home = Path.home()
check(mode in ('passive', 'listen', 'uno', 'at', 'plain') and
      Path('/.dockerenv').exists() and os.getuid() == 65534 and
      os.listdir('/sys/class/net') == ['lo'] and home.parent == Path('/tmp') and
      Path.cwd() == Path('/work'), 'guest')
out = home/'result'
out.mkdir()
path = home/'voyage.fodt'
nonce = secrets.token_hex(8)
raw = content('long', nonce)
cut = raw.index('Section 75 ')
model = ['x'+raw[:cut-1], 'Next  manifest. '+raw[cut:]]
check(list(map(len, model)) == [5393, 470], 'generation')


def generate():
    body = []
    for p, index in zip(model, (2806, 195)):
        if mode != 'plain':
            p = p[:index]+'<text:soft-page-break/>'+p[index:]
        body.append(p.replace('  ', ' <text:s/>'))
    data = o.document(path, '</text:p><text:p>'.join(body))
    data = data.replace(b'<office:body>', b'''<office:styles
 xmlns:style="urn:oasis:names:tc:opendocument:xmlns:style:1.0"
 xmlns:fo="urn:oasis:names:tc:opendocument:xmlns:xsl-fo-compatible:1.0">
 <style:default-style style:family="paragraph">
 <style:text-properties fo:font-size="14pt"/></style:default-style>
 </office:styles><office:body>''')
    if mode != 'plain':
        data = data.replace(b'<office:text>', b'<office:text text:use-soft-page-breaks="true">')
    with path.open('xb') as f:
        f.write(data)
    return data


def xml():
    paragraphs, breaks = [], []
    t = '{urn:oasis:names:tc:opendocument:xmlns:text:1.0}'
    for p in ET.parse(path).iter(t+'p'):
        text = p.text
        for child in p:
            check(not len(child) and not child.attrib and child.text is None, 'markup')
            if child.tag == t+'s':
                text += ' '
            else:
                check(child.tag == t+'soft-page-break', 'tag')
                breaks.append(sum(map(len, paragraphs))+len(text))
            text += child.tail or ''
        paragraphs.append(text)
    check(paragraphs == model, 'text')
    return breaks


source = generate()
events = []
start = time.monotonic_ns()


def log(kind, value=None):
    events.append([int((time.monotonic_ns()-start)/1000), kind, value])


class Events(unohelper.Base, XDocumentEventListener):
    def documentEventOccured(self, event):
        log('event', event.EventName)

    def disposing(self, event):
        pass


pipe = 'voyage'+secrets.token_hex(16)
cmd = ['libreoffice', '--nologo', '--norestore', '--nofirststartwizard',
       '-env:UserInstallation='+(home/'office').as_uri()]
if mode != 'passive':
    proc = sp.Popen(cmd+['--nodefault', '--accept=pipe,name='+pipe+';urp;StarOffice.ComponentContext'],
                    start_new_session=True)

    def ready():
        for item in Path('/proc').glob('[0-9]*/comm'):
            try:
                pid = int(item.parent.name)
                if item.read_text().strip() == 'soffice.bin' and os.getpgid(pid) == proc.pid:
                    listener(pipe, pid)
                    return pid
            except (FileNotFoundError, ProcessLookupError, ValueError):
                continue

    owner = o.await_read(ready, 'listener', 20)
    ctx = uno.getComponentContext()
    resolver = ctx.ServiceManager.createInstanceWithContext('com.sun.star.bridge.UnoUrlResolver', ctx)
    remote = resolver.resolve('uno:pipe,name='+pipe+';urp;StarOffice.ComponentContext')
    desk = remote.ServiceManager.createInstanceWithContext('com.sun.star.frame.Desktop', remote)
    hub = remote.getValueByName('/singletons/com.sun.star.frame.theGlobalEventBroadcaster')
    watch = Events()
    hub.addDocumentEventListener(watch)

frames = {}
clock = threading.Event()


def capture():
    # Fixed sampling budget. Each frame has its own acquisition interval.
    for i in range(61):
        before = time.monotonic()
        log('begin', i)
        tmp = home/'strip.png'
        sp.run(['scrot', '-a', '0,994,145,30', str(tmp)], check=True)
        digest = sha256(tmp.read_bytes()).hexdigest()
        name = frames.setdefault(digest, str(len(frames))+'.png')
        tmp.replace(out/name)
        log('frame', name)
        if i < 60:
            clock.wait(max(0, before+.1-time.monotonic()))


def query():
    def uno_count():
        log('query', 'uno')
        log('uno', doc.CurrentController.PageCount)

    def access():
        log('query', 'at')
        Atspi.get_desktop(0)
        win = o.await_read(lambda: o.find_window(path), 'active', 20)
        check(win.get_process_id() == owner, 'owner')
        first = direct.snapshot(win)
        second = direct.snapshot(win)
        flow = compare(model, first, second, model, True)
        log('at', [int(first['pages']['total-pages']), list(map(len, flow))])

    order = [uno_count, access] if mode == 'uno' else [access, uno_count]
    for read in order:
        read()


sampler = threading.Thread(target=capture)
sampler.start()
log('launch')
if mode == 'passive':
    proc = sp.Popen(cmd+[str(path)], start_new_session=True)
else:
    doc = desk.loadComponentFromURL(path.as_uri(), '_blank', 0, ())
    log('returned')
    if mode != 'listen':
        query()
sampler.join()
check(sum(e[1] == 'frame' for e in events) == 61 and proc.poll() is None, 'capture')
sp.run(['scrot', str(out/'window.png')], check=True)
if mode not in ('listen', 'passive'):
    query()
    check(doc.URL == path.as_uri() and not doc.isModified(), 'identity')
log('end')
# No further readings of the live view. Shutdown only after the sample.
if mode == 'passive':
    os.killpg(proc.pid, 15)
else:
    hub.removeDocumentEventListener(watch)
    desk.terminate()
proc.wait()
check(path.read_bytes() == source, 'disk drift')
sp.run(['libreoffice', '--headless', '-env:UserInstallation='+(home/'pdf').as_uri(),
        '--convert-to', 'pdf', '--outdir', str(out), str(path)], check=True)
pdf = (out/'voyage.pdf').read_bytes()
counts = re.findall(rb'/Count\s+(\d+)', pdf)
pages = len(re.findall(rb'/Type\s*/Page\b', pdf))
check(counts == [str(pages).encode()] and pages > 0, 'flat PDF')
check(path.read_bytes() == source, 'disk drift')
(out/'result.json').write_text(json.dumps(dict(mode=mode, nonce=nonce, pdf=pages,
    source=sha256(source).hexdigest(), xml=xml(), events=events, frames=frames), indent=1))

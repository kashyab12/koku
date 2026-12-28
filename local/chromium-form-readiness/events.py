"""Keep selected ordinary Chromium startup trace events in guest serial output."""
import json,sys,re
from pathlib import Path
p=Path(sys.argv[1])
if not p.is_file():
    print('TRACE missing')
    sys.exit()
try:
    events=json.loads(p.read_bytes())['traceEvents']
except Exception as exc:
    print('TRACE invalid',p.stat().st_size,type(exc).__name__)
    sys.exit()
print('TRACE events',len(events))
for e in events:
    n=e.get('name','')
    a=e.get('args',{})
    if re.search('process_name|process_exit|terminat|crash|kill|disconnect|NetworkService|ChildProcess|ProcessLaunch|RendererMain|RenderProcessHostImpl::(Init|Process)|NavigationRequest|DidCommit|DidFinishNavigation|CommitNavigation|DocumentLoader|ParseHTML|DOMContentLoaded|domContentLoadedEvent|firstContentfulPaint|FileURLLoader|RenderFrameImpl::',n,re.I):
        print('EV',e.get('ts'),e.get('pid'),e.get('tid'),e.get('ph'),n,json.dumps(a,ensure_ascii=True)[:650])

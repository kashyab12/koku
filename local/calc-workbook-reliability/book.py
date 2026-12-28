from io import BytesIO
from xml.etree import ElementTree as ET
from zipfile import ZipFile

MIME = 'application/vnd.oasis.opendocument.spreadsheet'
BASE = 'urn:oasis:names:tc:opendocument:xmlns:'
NS = dict(office='office', table='table', text='text', of='of')
NS = {k: BASE + v + ':1.0' for k,v in NS.items()} | {'of': BASE+'of:1.2'}
T = '{'+NS['table']+'}'
O = '{'+NS['office']+'}'


def expected(layout, nonce, changed=False):
    factor, new = {'double': (2,7), 'triple': (3,9)}[layout]
    n = new if changed else 4
    guard = 10 + int(nonce[-2:],16)
    return [[[str(n), None], [str(n*factor), f'of:=[.A1]*{factor}'], ['Count', None]],
            [[str(guard), None], [str(guard+6), 'of:=[.A2]+6'], ['Count', None]],
            [[nonce[:6], None], ['Keep', None], ['Fixed', None]]]


def generate(layout, nonce):
    ns = ' '.join(f'xmlns:{k}="{v}"' for k,v in NS.items())
    doc = f'<office:document-content {ns} office:version="1.3"><office:body><office:spreadsheet><table:table table:name="Order"><table:table-column table:number-columns-repeated="3"/>'
    for i,row in enumerate(expected(layout, nonce)):
        doc += '<table:table-row>'
        for j,(value, formula) in enumerate(row):
            attrs = f'office:value-type="float" office:value="{value}"' if i<2 and j<2 else 'office:value-type="string"'
            if formula:
                attrs += f' table:formula="{formula}"'
            doc += f'<table:table-cell {attrs}><text:p>{value}</text:p></table:table-cell>'
        doc += '</table:table-row>'
    doc += '</table:table></office:spreadsheet></office:body></office:document-content>'
    out = BytesIO()
    with ZipFile(out,'w') as z:
        z.writestr('mimetype', MIME)
        z.writestr('content.xml', doc)
        z.writestr('META-INF/manifest.xml', f'<manifest:manifest xmlns:manifest="{BASE}manifest:1.0" manifest:version="1.3"><manifest:file-entry manifest:full-path="/" manifest:media-type="{MIME}"/><manifest:file-entry manifest:full-path="content.xml" manifest:media-type="text/xml"/></manifest:manifest>')
    return out.getvalue()


def read(data):
    with ZipFile(BytesIO(data)) as z:
        if z.read('mimetype').decode() != MIME or len(set(z.namelist())) != len(z.namelist()):
            raise ValueError('package')
        root = ET.fromstring(z.read('content.xml'))
    sheet, = root.iter(T+'table')
    rows = sheet.findall(T+'table-row')
    if sheet.get(T+'name') != 'Order' or len(rows) != 3:
        raise ValueError('sheet')
    result = []
    for i,row in enumerate(rows):
        if len(row)!=3 or row.get(T+'number-rows-repeated','1')!='1':
            raise ValueError('row')
        cells = []
        for j,cell in enumerate(row):
            if cell.tag!=T+'table-cell' or cell.get(T+'number-columns-repeated','1')!='1':
                raise ValueError('cell')
            numeric = i<2 and j<2
            if cell.get(O+'value-type')!=('float' if numeric else 'string'):
                raise ValueError('type')
            p, = cell.findall('text:p', NS)
            text = ''.join(p.itertext())
            if numeric and cell.get(O+'value')!=text:
                raise ValueError('cache')
            cells.append([text,cell.get(T+'formula')])
        result.append(cells)
    return result

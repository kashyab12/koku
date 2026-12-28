"""Decode only the generated 3x3 grids and their Calc serialization."""
from book import ET, T, O, NS, MIME, ZipFile, BytesIO
from compare import check

def grid(data):
    with ZipFile(BytesIO(data)) as z:
        check(len(set(z.namelist()))==len(z.namelist()) and
              z.read('mimetype').decode()==MIME and z.testzip() is None,'package')
        root = ET.fromstring(z.read('content.xml'))
    sheets = list(root.iter(T+'table'))
    check([s.get(T+'name') for s in sheets]==['Order','Other'],'disk sheets')
    for sheet in sheets:
        rows = sheet.findall(T+'table-row')
        check(len(rows)==3,'rows')
        for i,row in enumerate(rows):
            check(row.get(T+'number-rows-repeated','1')=='1' and len(row)==3,'row')
            for j,cell in enumerate(row):
                check(cell.tag==T+'table-cell' and
                      cell.get(T+'number-columns-repeated','1')=='1','column')
                numeric = i<2 and j<2
                check(cell.get(O+'value-type')==('float' if numeric else 'string'),'type')
                p, = cell
                check(p.tag=='{'+NS['text']+'}p' and len(p)==0,'paragraph')
                text = p.text
                check(text and text.isascii() and text.isprintable() and '=' not in text,'text')
                check(cell.get(O+'value')==(text if numeric else None),'cache')
                check(cell.get(O+'string-value',text)==text,'string')
                formula = cell.get(T+'formula')
                if numeric and j==1:
                    ref = 'A'+str(i+1)
                    check(formula and formula.startswith('of:=[.'+ref+']'),'formula')
                    text += '='+ref+formula[len('of:=[.'+ref+']'):]
                else:
                    check(formula is None,'unexpected formula')
                yield text

def record(target,sibling):
    return '\t'.join(['XML',*grid(target),*grid(sibling)])

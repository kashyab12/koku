from compare import check
import gi
gi.require_version("Atspi","2.0")
from gi.repository import Atspi as A

def child(n,*indices):
    for i in indices:
        n.clear_cache()
        n=n.get_child_at_index(i)
    return n

def focused(n):
    n.clear_cache()
    return n.get_state_set().contains(A.StateType.FOCUSED)

def addr(col,row):
    check(0<=col<3 and 0<=row<3,'bounds')
    return 'ABC'[col]+str(row+1)

def states(n,*flags):
    n.clear_cache()
    s=n.get_state_set()
    check(not s.contains(A.StateType.DEFUNCT), 'defunct')
    return [s.contains(getattr(A.StateType, f)) for f in flags]

def direct(b):
    panel = child(b.win,0,1,0,1)
    doc = child(panel,0,4)
    bar = child(panel,2)
    grid = child(doc,0)
    check(doc.get_name()==b.url+' - LibreOffice Spreadsheets','uri')
    check(doc.get_child_count() in (1,2) and focused(grid),'grid')
    editing = doc.get_child_count()==2
    for i,name,on in [(4,'Formula',not editing),(5,'Cancel',editing),(6,'Accept',editing)]:
        button = child(bar,i)
        check(button.get_name()==name and states(button,'SHOWING','VISIBLE','SENSITIVE','ENABLED')==[on]*4,'toolbar')
    box = child(bar,*([0]*8)).get_text(0,-1)
    buffer = '-'
    if editing:
        editor = child(doc,1)
        check(editor.get_name()=='Cell '+box and editor.get_child_count()==1,'editor')
        p = child(editor,0)
        check(p.get_role_name()=='paragraph' and all(states(p,'ACTIVE','FOCUSED','EDITABLE')),'focus')
        buffer = p.get_text(0,-1)
        check(buffer.isascii() and buffer.isdigit() and len(buffer)==1,'buffer')
    hits = []
    values = []
    for row in range(3):
        for col in range(3):
            cell = grid.get_accessible_at(row,col)
            name = addr(col,row)
            check(cell.get_name()==name,'cell')
            if ':' not in box:
                check(not states(cell,'SELECTED')[0] and not grid.is_selected(row,col),'selection')
            if focused(cell):
                hits.append(name)
            text = cell.get_text(0,-1)
            check('=' not in text, 'ambiguous display')
            formula = cell.get_attributes()['Formula']
            values.append(text + ('='+formula if formula else ''))
    return [doc.path,grid.path,grid.get_name(),box,str(grid.get_n_selected_children()),','.join(hits),buffer,*values]

def sample(target, guard):
    guard.verify(False)
    sibling = guard.request("read")[1:]
    target.verify(True)
    current = target.request("read")[1:]
    view = direct(target)
    target.verify(True)
    guard.verify(False)
    fields = current + view + sibling
    check(all(v and len(v)<=128 and v.isascii() and v.isprintable() for v in fields),'field')
    return '\t'.join(fields)

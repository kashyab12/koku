from compare import check
import subprocess


def view_args(b):
    return ['./view', b.title, str(b.pid), b.win.path, b.url]


def controls(target, guard):
    for index, reason in [(1, 'window'), (2, 'window'), (3, 'window'), (4, 'uri')]:
        args = view_args(target)
        # Different processes may use the same object path.
        args[index] = '/wrong' if index == 3 else view_args(guard)[index]
        result = subprocess.run(args, capture_output=True, text=True)
        check(result.returncode == 1 and not result.stdout and
              result.stderr == 'unsupported ' + reason + '\n', 'view control')
    print('REFUSED view title pid path uri')


def sample(target, guard):
    guard.verify(False)
    sibling = guard.request("read")[1:]
    target.verify(True)
    current = target.request("read")[1:]
    raw = subprocess.check_output(view_args(target), text=True)
    view = raw.removesuffix('\n').split('\t')
    check(raw.count('\n') == 1 and raw.endswith('\n') and len(view) == 16, 'view reply')
    target.verify(True)
    guard.verify(False)
    fields = current + view + sibling
    check(all(v and len(v)<=128 and v.isascii() and v.isprintable() for v in fields),'field')
    return '\t'.join(fields)

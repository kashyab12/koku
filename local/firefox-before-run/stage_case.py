from pathlib import Path
import sys
sys.path.insert(0, 'local/firefox-dialog-witness')
import stage_witness

here = Path(__file__).resolve().parent
plans = [s.split()[1:] for s in (here/'plan.txt').read_text().splitlines()[:2]]

if __name__ == '__main__':
    root = Path(sys.argv[1])
    stage_witness.plans = [' '.join(p) for p in plans]
    stage_witness.build(root, False)
    matrix = root/'local/desktop-matrix'
    serial = (matrix/'tasks.py').read_text()
    code = serial[:serial.index('def fresh(')] + (here/'fresh.py').read_text() + '\n\n' + serial[serial.index('def browser_task('):]
    candidate = matrix/'candidate.py'
    candidate.write_text(code)
    replace = stage_witness.stage.replace
    replace(candidate, 'def send(driver, key, before, after):',
            'def send(driver, key, before, after, left):')
    replace(candidate, 'driver.worker.run(command, budget=20000)', 'driver.worker.run(command, budget=left())')
    for i in range(2):
        file = root/f'guest{i}'
        replace(file, '    for app in firefox; do', '''    case ${pair%:*} in
        serial) export MODULE=tasks ;;
        probe) export MODULE=candidate ;;
        *) exit 2 ;;
    esac
    pair="mako:${pair#*:}"
    for app in firefox; do''')
        replace(file, 'matrix/tasks.py', 'matrix/$MODULE.py')
